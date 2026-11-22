import subprocess
import sys
from asyncio import to_thread
from uuid import uuid4

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, func, select

from app.db import engine, session_factory
from app.main import app
from app.models import Task, User


@pytest.fixture(scope="session", autouse=True)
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
                current = await conn.scalar(select(func.current_database()))
                assert current == name
            yield
    finally:
        await engine.dispose()
        await admin.execute(f"DROP DATABASE {name}")
        await admin.close()


@pytest.fixture
async def api():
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
