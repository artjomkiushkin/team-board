from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import paginate
from app.models import Comment, Task
from app.notifications import notify
from app.schemas import PageParams
from app.tasks import get_task, visible_to


async def list_comments(
    db: AsyncSession, task_id: int, user_id: int, params: PageParams
):
    await get_task(db, task_id, user_id)
    # К моменту чтения комментариев автор мог снять исполнителя с задачи.
    query = (
        select(Comment)
        .join(Task)
        .where(Comment.task_id == task_id, visible_to(user_id))
        .order_by(Comment.id)
    )
    return await paginate(db, query, params)


async def create_comment(
    db: AsyncSession, task_id: int, user_id: int, text: str
) -> Comment:
    task = await get_task(db, task_id, user_id, for_update=True)
    comment = Comment(task_id=task_id, author_id=user_id, text=text)
    db.add(comment)
    recipients = {task.author_id, *task.member_ids}
    message = f"Новый комментарий к задаче «{task.title}»"
    notify(db, task.id, recipients, user_id, message)
    await db.commit()
    return comment


async def own_comment(
    db: AsyncSession, comment_id: int, user_id: int
) -> Comment:
    task_id = await db.scalar(
        select(Comment.task_id).where(Comment.id == comment_id)
    )
    if task_id is None:
        raise HTTPException(404, "Комментарий не найден")
    await get_task(db, task_id, user_id, for_update=True)
    # Пока запрос ждал блокировку задачи, комментарий могли удалить.
    comment = await db.get(Comment, comment_id)
    if comment is None:
        raise HTTPException(404, "Комментарий не найден")
    if comment.author_id != user_id:
        raise HTTPException(
            403, "Только автор может изменить или удалить комментарий"
        )
    return comment


async def update_comment(
    db: AsyncSession, comment_id: int, user_id: int, text: str
) -> Comment:
    comment = await own_comment(db, comment_id, user_id)
    if comment.text != text:
        comment.text = text
        comment.updated_at = datetime.now(UTC)
        await db.commit()
    return comment


async def delete_comment(db: AsyncSession, comment_id: int, user_id: int):
    comment = await own_comment(db, comment_id, user_id)
    await db.delete(comment)
    await db.commit()
