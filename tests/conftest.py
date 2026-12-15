import subprocess
import sys
from asyncio import to_thread
from uuid import uuid4

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, func, select

from app.db import engine, session_factory
from app.models import Task, User


@pytest.fixture(scope="session")
async def test_database():
    name = "test_" + uuid4().hex
    admin = await asyncpg.connect()
    await admin.execute(f"CREATE DATABASE {name}")
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("PGDATABASE", name)
            await to_thread(
                subprocess.run,
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                check=True,
            )
            async with engine.connect() as conn:
                # Перед очисткой таблиц проверяем имя тестовой базы.
                current = await conn.scalar(select(func.current_database()))
                assert current == name
            yield
    finally:
        await engine.dispose()
        await admin.execute(f"DROP DATABASE {name}")
        await admin.close()


@pytest.fixture
async def api(test_database):
    from app.main import app

    async with session_factory() as db:
        await db.execute(delete(Task))
        await db.execute(delete(User))
        await db.commit()
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://test"
    ) as http:

        async def send(method, path, headers=None, expected=200, json=None):
            result = await http.request(
                method, path, headers=headers, json=json
            )
            assert result.status_code == expected, (method, path, result.text)
            if result.content:
                return result.json()

        yield send


@pytest.fixture
async def team(api):
    users = []
    for login in ("anna", "boris", "vera"):
        data = {"login": login, "password": "Testing-123"}
        profile = {**data, "first_name": login, "last_name": "Иванова"}
        user = await api("POST", "/auth/register", expected=201, json=profile)
        tokens = await api("POST", "/auth/login", json=data)
        headers = {"Authorization": "Bearer " + tokens["access_token"]}
        users.append((user["id"], headers))
    return users


@pytest.fixture
def create_task(api, team):
    _, anna = team[0]

    async def create(title, kind, members, status="planned", by=anna):
        data = {"title": title, "type": kind, "member_ids": members}
        task = await api("POST", "/tasks", anna, 201, json=data)
        if status != "planned":
            path = f"/tasks/{task['id']}"
            await api("PATCH", path, by, json={"status": status})
        return task["id"]

    return create


@pytest.fixture
async def task_path(create_task, team):
    (a, _), (b, _), _ = team
    task_id = await create_task("Поиск", "bug", [a, b])
    return f"/tasks/{task_id}"
