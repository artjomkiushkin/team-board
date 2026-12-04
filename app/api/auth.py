from fastapi import APIRouter, HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.db import Database
from app.models import User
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
from app.security import (
    CurrentUser,
    hash_password,
    issue_token,
    token_owner,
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


@router.post("/auth/refresh")
async def refresh(data: Refresh, db: Database) -> AccessToken:
    """Обновляет доступ по действующему refresh-токену."""
    user = await token_owner(db, data.refresh_token, "refresh")
    return AccessToken(access_token=issue_token(user, "access"))


@router.patch("/auth/password", status_code=204)
async def change_password(
    data: PasswordChange, user: CurrentUser, db: Database
):
    """Смена пароля отзывает все ранее выданные токены."""
    if not await verify_password(data.old_password, user.password_hash):
        raise HTTPException(401, "Неверный текущий пароль")
    if data.old_password == data.new_password:
        raise HTTPException(422, "Новый пароль совпадает с текущим")

    new_hash = await hash_password(data.new_password)
    result = await db.execute(
        update(User)
        .where(User.id == user.id, User.token_version == user.token_version)
        .values(password_hash=new_hash, token_version=user.token_version + 1)
    )
    if not result.rowcount:
        raise HTTPException(401, "Пароль уже изменен")
    await db.commit()


@router.get("/users", response_model=UserRead)
async def find_user(login: Login, user: CurrentUser, db: Database):
    """Ищет исполнителя по точному логину."""
    member = await get_user_by_login(db, login)
    if member is None:
        raise HTTPException(404, "Пользователь не найден")
    return member
