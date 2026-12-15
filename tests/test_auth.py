from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import select

from app.constants import JWT_ALGORITHM
from app.db import session_factory
from app.models import User
from app.security import secret


def bearer(token):
    return {"Authorization": "Bearer " + token}


async def test_registration_and_search(api):
    login = {"login": "anna", "password": "Test-123"}
    profile = {**login, "first_name": " Анна ", "last_name": "Иванова"}
    register = "/auth/register"
    short = {**profile, "password": "private"}
    error = await api("POST", register, expected=422, json=short)
    assert "private" not in str(error)
    mixed_case = {**profile, "login": "Anna"}
    user = await api("POST", register, expected=201, json=mixed_case)
    async with session_factory() as db:
        stored = await db.scalar(select(User).where(User.login == "anna"))
    assert stored is not None
    assert stored.id > 0
    assert user == {
        "id": stored.id,
        "login": "anna",
        "first_name": "Анна",
        "last_name": "Иванова",
    }
    assert stored.password_hash.startswith("$argon2id$")
    assert login["password"] not in stored.password_hash

    await api("POST", register, expected=409, json=profile)
    bad = {**login, "login": "' OR 1=1 --"}
    await api("POST", "/auth/login", expected=422, json=bad)
    tokens = await api("POST", "/auth/login", json=login)
    anna = bearer(tokens["access_token"])
    assert await api("GET", "/users?login=ANNA", anna) == user
    await api("GET", "/users?login=missing", anna, 404)


async def check_invalid_tokens(api, tokens):
    access = tokens["access_token"]
    claims = jwt.decode(access, secret, algorithms=[JWT_ALGORITHM])
    claims["exp"] = datetime.now(UTC) - timedelta(minutes=1)
    expired = jwt.encode(claims, secret, algorithm=JWT_ALGORITHM)
    for invalid in [expired, access + "invalid", tokens["refresh_token"]]:
        await api("GET", "/stats", bearer(invalid), 401)

    wrong = {"refresh_token": access}
    await api("POST", "/auth/refresh", expected=401, json=wrong)


async def test_tokens_and_password(api):
    login = {"login": "vera", "password": "old-password"}
    profile = {**login, "first_name": "Вера", "last_name": "Петрова"}
    await api("POST", "/auth/register", expected=201, json=profile)
    tokens = await api("POST", "/auth/login", json=login)
    access = tokens["access_token"]
    refresh = {"refresh_token": tokens["refresh_token"]}
    await check_invalid_tokens(api, tokens)

    url = "/auth/refresh"
    renewed = await api("POST", url, json=refresh)
    assert renewed["access_token"] != access
    again = await api("POST", url, json=refresh)
    assert again["access_token"] != renewed["access_token"]
    vera = bearer(again["access_token"])
    await api("GET", "/board", vera)
    for old, new, code in [
        ("wrong-pass", "new-password", 401),
        ("old-password", "old-password", 422),
        ("old-password", "new-password", 204),
    ]:
        change = {"old_password": old, "new_password": new}
        await api("PATCH", "/auth/password", vera, code, json=change)
    await api("GET", "/board", vera, 401)
    await api("POST", url, expected=401, json=refresh)
    await api("POST", "/auth/login", expected=401, json=login)
    login["password"] = "new-password"
    await api("POST", "/auth/login", json=login)
