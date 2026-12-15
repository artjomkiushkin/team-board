from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import paginate
from app.models import Notification, Task
from app.schemas import NotificationFilters

STATUSES = {
    "planned": "Запланировано",
    "in_progress": "В работе",
    "done": "Готово",
}


def notify(
    db: AsyncSession,
    task_id: int | None,
    recipients: set[int],
    actor_id: int,
    message: str,
) -> None:
    for user_id in recipients - {actor_id}:
        db.add(Notification(user_id=user_id, task_id=task_id, message=message))


def notify_assignment(db: AsyncSession, task: Task, members: set[int]):
    message = f"Назначена задача «{task.title}»"
    notify(db, task.id, members, task.author_id, message)


def notify_changes(
    db: AsyncSession,
    task: Task,
    actor_id: int,
    old_members: set[int],
    old_status: str,
) -> None:
    members = set(task.member_ids)
    notify_assignment(db, task, members - old_members)
    removed = old_members - members
    # Бывшему исполнителю не показываем новое название задачи.
    cancellation = f"Отменено назначение на задачу № {task.id}"
    notify(db, task.id, removed, actor_id, cancellation)

    message = f"Изменена задача «{task.title}»"
    if task.status != old_status:
        message = f"Задача «{task.title}». Статус «{STATUSES[task.status]}»"
    recipients = (members & old_members) | {task.author_id}
    notify(db, task.id, recipients, actor_id, message)


async def list_notifications(
    db: AsyncSession, user_id: int, filters: NotificationFilters
):
    query = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
    )
    if filters.unread_only:
        query = query.where(Notification.read_at.is_(None))
    return await paginate(db, query, filters)


async def mark_read(
    db: AsyncSession, user_id: int, notification_id: int | None = None
) -> None:
    query = update(Notification).where(Notification.user_id == user_id)
    if notification_id is None:
        query = query.where(Notification.read_at.is_(None))
    else:
        query = query.where(Notification.id == notification_id)
    read_at = func.coalesce(Notification.read_at, func.now())
    result = await db.execute(query.values(read_at=read_at))
    if notification_id is not None and not result.rowcount:
        raise HTTPException(404, "Уведомление не найдено")
    await db.commit()
