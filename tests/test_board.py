from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.db import session_factory
from app.models import Task


async def test_filters_and_pages(api, team):
    (a, anna), (b, boris), _ = team
    start = datetime(2026, 1, 1, tzinfo=ZoneInfo("Europe/Moscow"))
    first = Task(
        title="А", type="bug", status="done", author_id=a, created_at=start
    )
    second = Task(title="Б", type="chore", author_id=a, created_at=start)
    tomorrow = start + timedelta(days=1)
    third = Task(title="В", type="bug", author_id=b, created_at=tomorrow)
    async with session_factory() as db:
        db.add_all([first, second, third])
        await db.commit()
    assert (await api("GET", "/tasks", anna))["total"] == 2
    await api("PATCH", f"/tasks/{third.id}", boris, json={"member_ids": [a]})
    filters = f"type=bug&author_id={a}&date=2026-01-01"
    for query, ids in [
        ("type=bug", [third.id, first.id]),
        ("date=2026-01-01", [second.id, first.id]),
        ("status=done", [first.id]),
        (f"author_id={b}", [third.id]),
        (filters + "&status=done", [first.id]),
        (filters + "&status=planned", []),
    ]:
        page = await api("GET", "/tasks?" + query, anna)
        assert page["total"] == len(ids)
        assert [item["id"] for item in page["items"]] == ids

    pages = [[third.id], [second.id], [first.id], []]
    for number, ids in enumerate(pages, start=1):
        page = await api("GET", f"/tasks?size=1&page={number}", anna)
        assert page["total"] == 3 and page["page"] == number
        assert page["size"] == 1
        assert [item["id"] for item in page["items"]] == ids
    await api("GET", "/tasks?size=100", anna)
    invalid = ["size=101", "size=0", "page=0", "status=new", "author_id=-1"]
    dates = ["0", "86400", "2026-02-29", "2026-01-01T00:00:00"]
    for query in invalid + ["date=" + day for day in dates]:
        await api("GET", "/tasks?" + query, anna, 422)


async def test_board_and_stats(api, team):
    (a, anna), (b, boris), (v, vera) = team
    empty = {"planned": [], "in_progress": [], "done": []}
    assert await api("GET", "/board", anna) == empty
    tasks = [("Поиск", "done"), ("Меню", "done"), ("Корзина", "in_progress")]
    for title, status in tasks:
        data = {"title": title, "type": "feature", "member_ids": [a, b, v]}
        task = await api("POST", "/tasks", anna, 201, json=data)
        path = f"/tasks/{task['id']}"
        await api("PATCH", path, boris, json={"status": status})
    board = await api("GET", "/board", anna)
    assert {item["title"] for item in board["done"]} == {"Поиск", "Меню"}
    assert [item["title"] for item in board["in_progress"]] == ["Корзина"]
    assert board["planned"] == []

    path = f"/tasks/{board['done'][0]['id']}"
    await api("PATCH", path, vera, json={"status": "done"})
    for user in [anna, boris, vera]:
        stats = await api("GET", "/stats", user)
        assert stats == {"total": 3, "planned": 0, "in_progress": 1, "done": 2}
    await api("PATCH", path, anna, json={"status": "in_progress"})
    assert (await api("GET", "/stats", anna))["done"] == 1
    await api("DELETE", path, anna, 204)
    assert (await api("GET", "/stats", anna))["total"] == 2
