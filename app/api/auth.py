from fastapi import APIRouter

from app import auth
from app.db import Database
from app.schemas import (
    AccessToken,
    Credentials,
    Login,
    PasswordChange,
    Refresh,
    Registration,
    Tokens,
    UserRead,
)
from app.security import CurrentUser

router = APIRouter(tags=["Пользователи"])


@router.post("/auth/register", status_code=201, response_model=UserRead)
async def register(data: Registration, db: Database):
    """Регистрирует пользователя с уникальным логином."""
    return await auth.register(db, data)


@router.post("/auth/login")
async def login(data: Credentials, db: Database) -> Tokens:
    """Выдает пару токенов после проверки пароля."""
    return await auth.login(db, data)


@router.post("/auth/refresh")
async def refresh(data: Refresh, db: Database) -> AccessToken:
    """Выдает новый access-токен.

    Один refresh-токен можно использовать несколько раз до истечения
    срока действия или смены пароля.
    """
    return await auth.refresh(db, data.refresh_token)


@router.patch("/auth/password", status_code=204)
async def change_password(
    data: PasswordChange, user: CurrentUser, db: Database
):
    """Смена пароля отзывает все ранее выданные токены."""
    await auth.change_password(db, user, data)


@router.get("/users", response_model=UserRead)
async def find_user(login: Login, user: CurrentUser, db: Database):
    """Ищет исполнителя по точному логину."""
    return await auth.find_user(db, login)
