from typing import Annotated

from fastapi import APIRouter, Query

from app import notifications
from app.api import PathId
from app.db import Database
from app.schemas import NotificationFilters, NotificationPage
from app.security import CurrentUser

router = APIRouter(prefix="/notifications", tags=["Уведомления"])


@router.get("")
async def list_notifications(
    filters: Annotated[NotificationFilters, Query()],
    user: CurrentUser,
    db: Database,
) -> NotificationPage:
    """Возвращает уведомления текущего пользователя, начиная с последних.

    События включают назначение, снятие исполнителя, изменение задачи,
    новый комментарий и удаление задачи. Автор действия уведомление
    не получает. После удаления задачи `task_id` равен `null`.
    """
    return await notifications.list_notifications(db, user.id, filters)


@router.patch("/{notification_id}/read", status_code=204)
async def mark_read(notification_id: PathId, user: CurrentUser, db: Database):
    """Отмечает уведомление как прочитанное."""
    await notifications.mark_read(db, user.id, notification_id)


@router.patch("/read-all", status_code=204)
async def mark_all_read(user: CurrentUser, db: Database):
    """Отмечает все уведомления текущего пользователя как прочитанные."""
    await notifications.mark_read(db, user.id)
