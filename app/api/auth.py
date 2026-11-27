from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db import Database
from app.models import User
from app.schemas import (
    Credentials,
    Login,
    Registration,
    Tokens,
    UserRead,
)
from app.security import (
    CurrentUser,
    hash_password,
    issue_token,
    verify_password,
)

router = APIRouter(tags=["Пользователи"])


async def get_user_by_login(db: Database, login: str) -> User | None:
    return await db.scalar(select(User).where(User.login == login))


@router.post("/auth/register", status_code=201, response_model=UserRead)
async def register(data: Registration, db: Database):
    """Регистрирует пользователя с уникальным логином."""
    user = User(
        login=data.login,
        first_name=data.first_name,
        last_name=data.last_name,
        password_hash=await hash_password(data.password),
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Логин занят") from None
    return user


@router.post("/auth/login")
async def login(data: Credentials, db: Database) -> Tokens:
    """Выдает пару токенов после проверки пароля."""
    user = await get_user_by_login(db, data.login)
    if user is None or not await verify_password(
        data.password, user.password_hash
    ):
        raise HTTPException(401, "Неверный логин или пароль")
    return Tokens(
        access_token=issue_token(user, "access"),
        refresh_token=issue_token(user, "refresh"),
    )


@router.get("/users", response_model=UserRead)
async def find_user(login: Login, user: CurrentUser, db: Database):
    """Ищет исполнителя по точному логину."""
    member = await get_user_by_login(db, login)
    if member is None:
        raise HTTPException(404, "Пользователь не найден")
    return member
