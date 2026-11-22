from app.db import session_factory
from app.models import User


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
