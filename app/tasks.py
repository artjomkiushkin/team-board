from fastapi import HTTPException
from sqlalchemy import Date, case, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import lazyload

from app.constants import RECOMMENDATION_LIMIT
from app.db import paginate
from app.models import Task, User
from app.notifications import notify, notify_assignment, notify_changes
from app.schemas import (
    Board,
    Recommendation,
    Statistics,
    TaskCard,
    TaskCreate,
    TaskFilters,
    TaskUpdate,
)


def assigned_to(user_id: int):
    return Task.members.any(User.id == user_id)


def visible_to(user_id: int):
    return or_(Task.author_id == user_id, assigned_to(user_id))


async def get_task(
    db: AsyncSession, task_id: int, user_id: int, *, for_update: bool = False
) -> Task:
    task = await db.get(
        Task, task_id, with_for_update=for_update, populate_existing=True
    )
    # Пока запрос ждал блокировку, автор мог сменить исполнителей.
    if task is None or (
        task.author_id != user_id and user_id not in task.member_ids
    ):
        raise HTTPException(404, "Задача не найдена")
    return task


async def find_members(db: AsyncSession, ids: list[int]) -> list[User]:
    if not ids:
        return []
    query = select(User).where(User.id.in_(ids)).order_by(User.id)
    members = list(await db.scalars(query))
    if len(members) != len(ids):
        raise HTTPException(422, "Неизвестный участник")
    return members


async def create_task(
    db: AsyncSession, data: TaskCreate, author_id: int
) -> Task:
    members = await find_members(db, data.member_ids)
    fields = data.model_dump(exclude={"member_ids"})
    task = Task(author_id=author_id, members=members, **fields)
    db.add(task)
    await db.flush()
    notify_assignment(db, task, set(task.member_ids))
    await db.commit()
    return task


async def update_task(
    db: AsyncSession, task_id: int, data: TaskUpdate, user_id: int
) -> Task:
    if not data:
        raise HTTPException(422, "Укажите хотя бы одно изменение")
    task = await get_task(db, task_id, user_id, for_update=True)
    changes = data.copy()
    if task.author_id != user_id and set(changes) != {"status"}:
        raise HTTPException(403, "Участник может изменить только статус")
    old_members = set(task.member_ids)
    old_status = task.status
    if "member_ids" in changes:
        task.members = await find_members(db, changes.pop("member_ids"))
    for field, value in changes.items():
        setattr(task, field, value)
    if db.is_modified(task):
        notify_changes(db, task, user_id, old_members, old_status)

    # Задача засчитывается тем, кто был исполнителем при ее закрытии.
    if task.status != old_status and "done" in (old_status, task.status):
        await db.refresh(task, ["completed_by"])
        task.completed_by = list(task.members) if task.status == "done" else []
    await db.commit()
    return task


async def delete_task(db: AsyncSession, task_id: int, user_id: int) -> None:
    task = await get_task(db, task_id, user_id, for_update=True)
    if task.author_id != user_id:
        raise HTTPException(403, "Только автор может удалить задачу")
    message = f"Удалена задача № {task.id} «{task.title}»"
    notify(db, None, set(task.member_ids), user_id, message)
    await db.delete(task)
    await db.commit()


def get_task_conditions(user_id: int, filters: TaskFilters):
    conditions = [visible_to(user_id)]
    if filters.type:
        conditions.append(Task.type == filters.type)
    if filters.status:
        conditions.append(Task.status == filters.status)
    if filters.author_id:
        conditions.append(Task.author_id == filters.author_id)
    if filters.date:
        # День создания задачи определяем по московскому времени.
        local_time = func.timezone("Europe/Moscow", Task.created_at)
        conditions.append(cast(local_time, Date) == filters.date)
    return conditions


async def list_tasks(db: AsyncSession, user_id: int, filters: TaskFilters):
    conditions = get_task_conditions(user_id, filters)
    query = (
        select(Task)
        .where(*conditions)
        .order_by(Task.created_at.desc(), Task.id.desc())
    )
    return await paginate(db, query, filters)


async def get_board(db: AsyncSession, user_id: int) -> Board:
    query = (
        select(Task)
        .options(lazyload(Task.members))
        .where(visible_to(user_id))
        .order_by(Task.created_at.desc(), Task.id.desc())
    )
    board = Board()
    for task in await db.scalars(query):
        getattr(board, task.status).append(TaskCard.model_validate(task))
    return board


async def count_tasks_by(
    db: AsyncSession, column, *conditions
) -> dict[str, int]:
    query = (
        select(column, func.count(Task.id)).where(*conditions).group_by(column)
    )
    result = await db.execute(query)
    return dict(result.all())


async def get_stats(db: AsyncSession, user_id: int) -> Statistics:
    counts = await count_tasks_by(db, Task.status, visible_to(user_id))
    return Statistics(total=sum(counts.values()), **counts)


async def get_suggested_tasks(
    db: AsyncSession, user_id: int, counts: dict[str, int]
) -> list[Task]:
    score = case(counts, value=Task.type)
    query = (
        select(Task)
        .options(lazyload(Task.members))
        .where(
            assigned_to(user_id),
            Task.status == "planned",
            Task.type.in_(counts.keys()),
        )
        .order_by(score.desc(), Task.created_at, Task.id)
        .limit(RECOMMENDATION_LIMIT)
    )
    return list(await db.scalars(query))


async def recommendations(
    db: AsyncSession, user_id: int
) -> list[Recommendation]:
    counts = await count_tasks_by(
        db,
        Task.type,
        Task.completed_by.any(User.id == user_id),
        Task.status == "done",
    )
    if not counts:
        return []

    tasks = await get_suggested_tasks(db, user_id, counts)
    return [
        Recommendation(
            task=TaskCard.model_validate(task),
            completed_count=counts[task.type],
            reason=f"Выполнено задач типа {task.type} — {counts[task.type]}",
        )
        for task in tasks
    ]
