from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notification, Task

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
    notify(
        db,
        task.id,
        members,
        task.author_id,
        f"Назначена задача «{task.title}»",
    )


def notify_changes(
    db: AsyncSession,
    task: Task,
    actor_id: int,
    old_members: set[int],
    old_status: str,
) -> None:
    members = set(task.member_ids)
    notify_assignment(db, task, members - old_members)
    notify(
        db,
        task.id,
        old_members - members,
        actor_id,
        f"Отменено назначение на задачу № {task.id}",
    )
    message = f"Изменена задача «{task.title}»"
    if task.status != old_status:
        message = f"Задача «{task.title}». Статус «{STATUSES[task.status]}»"
    recipients = (members & old_members) | {task.author_id}
    notify(db, task.id, recipients, actor_id, message)
