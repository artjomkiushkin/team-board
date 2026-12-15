import asyncio

from sqlalchemy import func, select, text

from app.db import session_factory
from app.models import User, task_members
from app.tasks import get_task


async def check_no_access(api, path, headers):
    await api("GET", path, headers, 404)
    await api("PATCH", path, headers, 404, json={"status": "done"})
    await api("DELETE", path, headers, 404)
    assert (await api("GET", "/tasks", headers))["total"] == 0
    assert (await api("GET", "/stats", headers))["total"] == 0
    assert (await api("GET", "/board", headers))["planned"] == []


async def test_task_and_members(api, team):
    (a, anna), (b, boris), (v, vera) = team
    data = {"title": " O'Reilly ", "type": "chore", "member_ids": [v, b]}
    task = await api("POST", "/tasks", anna, 201, json=data)
    assert task["title"] == "O'Reilly"
    assert task["status"] == "planned" and task["author_id"] == a
    assert task["member_ids"] == [b, v]
    path = f"/tasks/{task['id']}"
    assert await api("GET", path, boris) == task

    for change in [{"title": "Другое", "status": "done"}, {"member_ids": []}]:
        await api("PATCH", path, boris, 403, json=change)
    await api("DELETE", path, vera, 403)
    invalid = {"title": "Не сохранится", "member_ids": [b, v + 100]}
    await api("PATCH", path, anna, 422, json=invalid)
    assert await api("GET", path, anna) == task

    change = {"title": "Поиск", "description": "На главной", "type": "feature"}
    edited = await api("PATCH", path, anna, json=change)
    assert edited == {**task, **change}
    for ids in [[v], [], [a, v]]:
        result = await api("PATCH", path, anna, json={"member_ids": ids})
        assert result["member_ids"] == ids
    await check_no_access(api, path, boris)

    await api("DELETE", path, anna, 204)
    await api("GET", path, anna, 404)
    async with session_factory() as db:
        assert await db.scalar(select(task_members)) is None
        assert await db.scalar(select(func.count(User.id))) == 3


async def test_status_change_during_removal(api, team, create_task):
    (a, anna), (b, boris), _ = team
    task_id = await create_task("Поиск", "bug", [b])
    path = f"/tasks/{task_id}"
    blocked = text("""
        SELECT 1 FROM pg_locks
        WHERE NOT granted AND pg_backend_pid() = ANY(pg_blocking_pids(pid))
    """)

    async with session_factory() as db:
        task = await get_task(db, task_id, a, for_update=True)
        task.members = []
        await db.flush()

        async with asyncio.timeout(5), asyncio.TaskGroup() as group:
            group.create_task(
                api("PATCH", path, boris, 404, json={"status": "done"})
            )
            # Анна сохраняет изменения, пока Борис пытается закрыть задачу.
            while not await db.scalar(blocked):
                await asyncio.sleep(0.01)
            await db.commit()

    saved = await api("GET", path, anna)
    assert saved["member_ids"] == []
    assert saved["status"] == "planned"


async def test_task_validation(api, team):
    user_id, anna = team[0]
    for length, code in [(0, 422), (1, 201), (200, 201), (201, 422)]:
        data = {"title": "я" * length, "type": "bug"}
        await api("POST", "/tasks", anna, code, json=data)
    data = {"title": "Я", "type": "bug"}
    task = await api("POST", "/tasks", anna, 201, json=data)
    path = f"/tasks/{task['id']}"
    for changes in [
        {},
        {"title": "  "},
        {"title": "x\x00y"},
        {"author_id": user_id},
        {"type": "other"},
        {"status": "closed"},
        {"description": "я" * 2001},
        {"description": None},
        {"member_ids": None},
        {"member_ids": [0]},
        {"member_ids": [user_id, user_id]},
    ]:
        error = await api("PATCH", path, anna, 422, json=changes)
        assert error["detail"]
    assert await api("GET", path, anna) == task
    await api("GET", "/tasks/0", anna, 422)


async def test_guest(api):
    paths = {
        "GET": [
            "/tasks",
            "/tasks/1",
            "/board",
            "/stats",
            "/users?login=anna",
            "/me/recommendations",
            "/tasks/1/comments",
            "/notifications",
        ],
        "POST": ["/tasks", "/tasks/1/comments"],
        "PATCH": [
            "/auth/password",
            "/tasks/1",
            "/comments/1",
            "/notifications/1/read",
            "/notifications/read-all",
        ],
        "DELETE": ["/tasks/1", "/comments/1"],
    }
    for method, urls in paths.items():
        for url in urls:
            await api(method, url, expected=401)
