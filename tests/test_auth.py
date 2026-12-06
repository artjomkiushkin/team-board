from datetime import UTC, datetime, timedelta

import jwt

from app.db import session_factory
from app.models import User
from app.security import secret


async def test_registration_and_search(api):
    login = {"login": "Anna", "password": "Test-123"}
    data = {**login, "first_name": " Анна ", "last_name": "Иванова"}
    register = "/auth/register"
    short = {**data, "password": "private"}
    error = await api("POST", register, expected=422, json=short)
    assert "private" not in str(error)
    user = await api("POST", register, expected=201, json=data)
    assert user == {
        "id": user["id"],
        "login": "anna",
        "first_name": "Анна",
        "last_name": "Иванова",
    }
    async with session_factory() as db:
        stored = (await db.get(User, user["id"])).password_hash
        assert stored.startswith("$argon2id$")
        assert login["password"] not in stored

    data["login"] = "anna"
    login["login"] = "anna"
    await api("POST", register, expected=409, json=data)
    bad = {**login, "login": "' OR 1=1 --"}
    await api("POST", "/auth/login", expected=422, json=bad)
    tokens = await api("POST", "/auth/login", json=login)
    anna = {"Authorization": "Bearer " + tokens["access_token"]}
    assert await api("GET", "/users?login=ANNA", anna) == user
    await api("GET", "/users?login=missing", anna, 404)


async def test_tokens_and_password(api):
    login = {"login": "vera", "password": "old-password"}
    profile = {**login, "first_name": "Вера", "last_name": "Петрова"}
    await api("POST", "/auth/register", expected=201, json=profile)
    tokens = await api("POST", "/auth/login", json=login)
    access = tokens["access_token"]
    refresh = {"refresh_token": tokens["refresh_token"]}
    claims = jwt.decode(access, secret, algorithms=["HS256"])
    claims["exp"] = datetime.now(UTC) - timedelta(minutes=1)
    expired = jwt.encode(claims, secret, algorithm="HS256")
    for invalid in [expired, access + "invalid", tokens["refresh_token"]]:
        await api("GET", "/stats", {"Authorization": "Bearer " + invalid}, 401)

    url = "/auth/refresh"
    await api("POST", url, expected=401, json={"refresh_token": access})
    renewed = await api("POST", url, json=refresh)
    assert renewed["access_token"] != access
    vera = {"Authorization": "Bearer " + renewed["access_token"]}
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
