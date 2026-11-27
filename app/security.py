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
    return jwt.encode(claims, secret, algorithm="HS256")


async def token_owner(db: AsyncSession, token: str, kind: str) -> User:
    error = HTTPException(
        401, "Недействительный токен", headers={"WWW-Authenticate": "Bearer"}
    )
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "exp", "kind", "version"]},
        )
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise error from None

    if claims["kind"] != kind or not 0 < user_id <= 2_147_483_647:
        raise error
    user = await db.get(User, user_id)
    if user is None or user.token_version != claims["version"]:
        raise error
    return user


async def current_user(
    db: Database,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer)
    ],
) -> User:
    if credentials is None:
        raise HTTPException(
            401, "Войдите в систему", headers={"WWW-Authenticate": "Bearer"}
        )
    return await token_owner(db, credentials.credentials, "access")


CurrentUser = Annotated[User, Depends(current_user)]
