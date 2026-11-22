from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Task, User
from app.schemas import TaskCreate, TaskUpdate


def visible_to(user_id: int):
    return or_(Task.author_id == user_id, Task.members.any(User.id == user_id))


async def get_task(
    db: AsyncSession, task_id: int, user_id: int, *, for_update: bool = False
) -> Task:
    query = select(Task).where(Task.id == task_id, visible_to(user_id))
    if for_update:
        query = query.with_for_update()
    task = await db.scalar(query)
    if task is None:
        raise HTTPException(404, "Задача не найдена")
    return task


async def find_members(db: AsyncSession, ids: list[int]) -> list[User]:
    if not ids:
        return []
    query = select(User).where(User.id.in_(ids)).order_by(User.id)
    members = list(await db.scalars(query))
    if len(members) != len(ids):
        raise HTTPException(
            422, "В списке участников есть неизвестный пользователь"
        )
    return members


async def create_task(
    db: AsyncSession, data: TaskCreate, author_id: int
) -> Task:
    members = await find_members(db, data.member_ids)
    task = Task(
        **data.model_dump(exclude={"member_ids"}),
        author_id=author_id,
        members=members,
    )
    db.add(task)
    await db.commit()
    return task


async def update_task(
    db: AsyncSession, task_id: int, data: TaskUpdate, user_id: int
) -> Task:
    task = await get_task(db, task_id, user_id, for_update=True)
    changes = data.model_dump(exclude_unset=True)
    if task.author_id != user_id and set(changes) != {"status"}:
        raise HTTPException(403, "Участник может изменить только статус")
    if "member_ids" in changes:
        task.members = await find_members(db, changes.pop("member_ids"))
    for field, value in changes.items():
        setattr(task, field, value)
    await db.commit()
    return task


async def delete_task(db: AsyncSession, task_id: int, user_id: int) -> None:
    task = await get_task(db, task_id, user_id, for_update=True)
    if task.author_id != user_id:
        raise HTTPException(403, "Только автор может удалить задачу")
    await db.delete(task)
    await db.commit()
