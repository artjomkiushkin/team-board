from typing import Annotated

from fastapi import APIRouter, Query

from app import tasks
from app.api import PathId
from app.db import Database
from app.schemas import (
    Board,
    Recommendation,
    Statistics,
    TaskCreate,
    TaskFilters,
    TaskPage,
    TaskRead,
    TaskUpdate,
)
from app.security import CurrentUser

router = APIRouter(tags=["Задачи"])


@router.post("/tasks", status_code=201, response_model=TaskRead)
async def create_task(data: TaskCreate, user: CurrentUser, db: Database):
    """Создает запланированную задачу от имени текущего пользователя."""
    return await tasks.create_task(db, data, user.id)


@router.get("/tasks")
async def list_tasks(
    filters: Annotated[TaskFilters, Query()], user: CurrentUser, db: Database
) -> TaskPage:
    """Выбирает доступные задачи. Дата создания указана по Москве."""
    return await tasks.list_tasks(db, user.id, filters)


@router.get("/tasks/{task_id}", response_model=TaskRead)
async def read_task(task_id: PathId, user: CurrentUser, db: Database):
    """Открывает задачу для автора и участников."""
    return await tasks.get_task(db, task_id, user.id)


@router.patch("/tasks/{task_id}", response_model=TaskRead)
async def edit_task(
    task_id: PathId, data: TaskUpdate, user: CurrentUser, db: Database
):
    """Автор редактирует карточку, участник может менять статус."""
    return await tasks.update_task(db, task_id, data, user.id)


@router.delete("/tasks/{task_id}", status_code=204)
async def delete_task(task_id: PathId, user: CurrentUser, db: Database):
    """Удаляет задачу, назначения и комментарии по запросу автора."""
    await tasks.delete_task(db, task_id, user.id)


@router.get("/board")
async def board(user: CurrentUser, db: Database) -> Board:
    """Группирует видимые задачи по колонкам."""
    return await tasks.get_board(db, user.id)


@router.get("/stats")
async def stats(user: CurrentUser, db: Database) -> Statistics:
    """Показывает общее число задач и количество в каждом статусе."""
    return await tasks.get_stats(db, user.id)


@router.get("/me/recommendations")
async def recommendations(
    user: CurrentUser, db: Database
) -> list[Recommendation]:
    """Возвращает до пяти задач со статусом `planned`, назначенных
    текущему пользователю.

    `completed_count` — число закрытых задач того же типа, в которых
    пользователь был исполнителем на момент закрытия. Если задачу
    открыли повторно, она не учитывается до следующего закрытия.

    В ответ входят задачи с `completed_count` больше нуля. Сначала идут
    задачи с наибольшим `completed_count`, при равенстве — более старые
    по `created_at`, затем с меньшим `id`.
    """
    return await tasks.recommendations(db, user.id)
