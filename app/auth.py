from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.schemas import (
    AccessToken,
    Credentials,
    PasswordChange,
    Registration,
    Tokens,
)
from app.security import (
    hash_password,
    issue_token,
    token_owner,
    verify_password,
)


async def get_user_by_login(db: AsyncSession, login: str) -> User | None:
    return await db.scalar(select(User).where(User.login == login))


async def register(db: AsyncSession, data: Registration) -> User:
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


async def login(db: AsyncSession, data: Credentials) -> Tokens:
    user = await get_user_by_login(db, data.login)
    if user is None or not await verify_password(
        data.password, user.password_hash
    ):
        raise HTTPException(401, "Неверный логин или пароль")
    return Tokens(
        access_token=issue_token(user, "access"),
        refresh_token=issue_token(user, "refresh"),
    )


async def refresh(db: AsyncSession, refresh_token: str) -> AccessToken:
    user = await token_owner(db, refresh_token, "refresh")
    return AccessToken(access_token=issue_token(user, "access"))


async def change_password(
    db: AsyncSession, user: User, data: PasswordChange
) -> None:
    if not await verify_password(data.old_password, user.password_hash):
        raise HTTPException(401, "Неверный текущий пароль")
    if data.old_password == data.new_password:
        raise HTTPException(422, "Новый пароль совпадает с текущим")

    new_hash = await hash_password(data.new_password)
    # Если другой запрос уже сменил пароль, не перезаписываем его.
    result = await db.execute(
        update(User)
        .where(User.id == user.id, User.token_version == user.token_version)
        .values(password_hash=new_hash, token_version=user.token_version + 1)
    )
    if not result.rowcount:
        raise HTTPException(401, "Пароль уже изменен")
    await db.commit()


async def find_user(db: AsyncSession, login: str) -> User:
    member = await get_user_by_login(db, login)
    if member is None:
        raise HTTPException(404, "Пользователь не найден")
    return member
