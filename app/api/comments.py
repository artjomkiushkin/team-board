from typing import Annotated

from fastapi import APIRouter, Query

from app import comments
from app.api import PathId
from app.db import Database
from app.schemas import CommentInput, CommentPage, CommentRead, PageParams
from app.security import CurrentUser

router = APIRouter(tags=["Комментарии"])


@router.get("/tasks/{task_id}/comments")
async def list_comments(
    task_id: PathId,
    params: Annotated[PageParams, Query()],
    user: CurrentUser,
    db: Database,
) -> CommentPage:
    """Возвращает комментарии к задаче в порядке создания."""
    return await comments.list_comments(db, task_id, user.id, params)


@router.post(
    "/tasks/{task_id}/comments", status_code=201, response_model=CommentRead
)
async def create_comment(
    task_id: PathId, data: CommentInput, user: CurrentUser, db: Database
):
    """Добавляет комментарий от автора задачи или исполнителя."""
    return await comments.create_comment(db, task_id, user.id, data.text)


@router.patch("/comments/{comment_id}", response_model=CommentRead)
async def edit_comment(
    comment_id: PathId, data: CommentInput, user: CurrentUser, db: Database
):
    """Изменяет текст собственного комментария при наличии доступа к задаче."""
    return await comments.update_comment(db, comment_id, user.id, data.text)


@router.delete("/comments/{comment_id}", status_code=204)
async def delete_comment(comment_id: PathId, user: CurrentUser, db: Database):
    """Удаляет собственный комментарий при наличии доступа к задаче."""
    await comments.delete_comment(db, comment_id, user.id)
