import os
from asyncio import to_thread
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import uuid4

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import JWT_ALGORITHM, MAX_INT32
from app.db import Database
from app.models import User

passwords = PasswordHash.recommended()
secret = os.environ["JWT_SECRET"]
if len(secret) < 32:
    raise RuntimeError("JWT_SECRET должен содержать не менее 32 символов")

bearer = HTTPBearer(auto_error=False)


async def hash_password(password: str) -> str:
    return await to_thread(passwords.hash, password)


async def verify_password(password: str, password_hash: str) -> bool:
    return await to_thread(passwords.verify, password, password_hash)


def issue_token(user: User, kind: str) -> str:
    lifetime = timedelta(minutes=15) if kind == "access" else timedelta(days=7)
    claims = {
        "sub": str(user.id),
        "version": user.token_version,
        "kind": kind,
        "exp": datetime.now(UTC) + lifetime,
        "jti": uuid4().hex,
    }
    return jwt.encode(claims, secret, algorithm=JWT_ALGORITHM)


def unauthorized(message: str = "Недействительный токен") -> HTTPException:
    return HTTPException(401, message, headers={"WWW-Authenticate": "Bearer"})


def decode_token(token: str, kind: str) -> tuple[int, int]:
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "exp", "kind", "version"]},
        )
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise unauthorized() from None

    if claims["kind"] != kind or not 0 < user_id <= MAX_INT32:
        raise unauthorized()
    return user_id, claims["version"]


async def token_owner(db: AsyncSession, token: str, kind: str) -> User:
    user_id, version = decode_token(token, kind)
    user = await db.get(User, user_id)
    if user is None or user.token_version != version:
        raise unauthorized()
    return user


async def current_user(
    db: Database,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer)
    ],
) -> User:
    if credentials is None:
        raise unauthorized("Войдите в систему")
    return await token_owner(db, credentials.credentials, "access")


CurrentUser = Annotated[User, Depends(current_user)]
