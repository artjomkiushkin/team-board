from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Task, User
from app.schemas import TaskCreate


def visible_to(user_id: int):
    return or_(Task.author_id == user_id, Task.members.any(User.id == user_id))


async def get_task(db: AsyncSession, task_id: int, user_id: int) -> Task:
    query = select(Task).where(Task.id == task_id, visible_to(user_id))
    task = await db.scalar(query)
    if task is None:
        raise HTTPException(404, "Задача не найдена")
    return task


async def create_task(
    db: AsyncSession, data: TaskCreate, author_id: int
) -> Task:
    task = Task(**data.model_dump(), author_id=author_id, members=[])
    db.add(task)
    await db.commit()
    return task
