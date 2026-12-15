from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.db import session_factory
from app.models import Task


async def create_dated_tasks(a, b):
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
    return first.id, second.id, third.id


async def check_page(api, headers, query, ids, total):
    page = await api("GET", "/tasks?" + query, headers)
    assert page["total"] == total
    assert [item["id"] for item in page["items"]] == ids
    return page


async def test_filters_and_pages(api, team):
    (a, anna), (b, boris), _ = team
    first, second, third = await create_dated_tasks(a, b)
    assert (await api("GET", "/tasks", anna))["total"] == 2
    await api("PATCH", f"/tasks/{third}", boris, json={"member_ids": [a]})
    filters = f"type=bug&author_id={a}&date=2026-01-01"
    for query, ids in [
        ("type=bug", [third, first]),
        ("date=2026-01-01", [second, first]),
        ("status=done", [first]),
        (f"author_id={b}", [third]),
        (filters + "&status=done", [first]),
        (filters + "&status=planned", []),
    ]:
        await check_page(api, anna, query, ids, total=len(ids))

    pages = [[third], [second], [first], []]
    for number, ids in enumerate(pages, start=1):
        query = f"size=1&page={number}"
        page = await check_page(api, anna, query, ids, total=3)
        assert page["page"] == number and page["size"] == 1

    await api("GET", "/tasks?size=100", anna)
    invalid = ["size=101", "size=0", "page=0", "status=new", "author_id=-1"]
    dates = ["0", "86400", "2026-02-29", "2026-01-01T00:00:00"]
    for query in invalid + ["date=" + day for day in dates]:
        await api("GET", "/tasks?" + query, anna, 422)


async def test_board_and_stats(api, team, create_task):
    (a, anna), (b, boris), (v, vera) = team
    empty = {"planned": [], "in_progress": [], "done": []}
    assert await api("GET", "/board", anna) == empty
    tasks = [("Поиск", "done"), ("Меню", "done"), ("Корзина", "in_progress")]
    for title, status in tasks:
        await create_task(title, "feature", [a, b, v], status, by=boris)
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


async def test_personal_recommendations(api, team, create_task):
    (_, anna), (b, boris), (v, vera) = team
    url = "/me/recommendations"
    assert await api("GET", url, boris) == []

    await create_task("Первая ошибка", "bug", [b, v], "done")
    await create_task("Вторая ошибка", "bug", [b], "done")
    await create_task("Меню", "feature", [b, v], "done")
    await create_task("Фильтр", "feature", [v], "done")
    await create_task("Без исполнителя", "bug", [])
    await create_task("Уже начата", "bug", [b], "in_progress")
    await create_task("Без опыта", "chore", [b, v])
    feature = await create_task("Экспорт", "feature", [b, v])
    bugs = [await create_task(f"Ошибка {i}", "bug", [b, v]) for i in range(6)]

    for user, expected in [(boris, bugs[:5]), (vera, [feature, *bugs[:4]])]:
        items = await api("GET", url, user)
        assert [item["task"]["id"] for item in items] == expected
        assert items[0]["completed_count"] == 2
        assert items[0]["task"]["type"] in items[0]["reason"]
    assert await api("GET", url, anna) == []


async def test_reassign_completed_task(api, team, create_task):
    (_, anna), (b, boris), (v, vera) = team
    task_id = await create_task("Поиск", "bug", [b], "done", by=boris)
    path = f"/tasks/{task_id}"
    bug = await create_task("Фильтр", "bug", [b, v])
    feature = await create_task("Экспорт", "feature", [b, v])

    async def recommendations(user):
        items = await api("GET", "/me/recommendations", user)
        return [item["task"]["id"] for item in items]

    changes = {"member_ids": [v], "status": "done"}
    await api("PATCH", path, anna, json=changes)
    await api("GET", path, boris, 404)
    assert await recommendations(boris) == [bug]
    assert await recommendations(vera) == []

    await api("PATCH", path, anna, json={"type": "feature"})
    assert await recommendations(boris) == [feature]
    assert await recommendations(vera) == []

    await api("PATCH", path, vera, json={"status": "in_progress"})
    assert await recommendations(boris) == []
    await api("PATCH", path, vera, json={"status": "done"})
    assert await recommendations(vera) == [feature]
    assert await recommendations(boris) == []

    await api("DELETE", path, anna, 204)
    assert await recommendations(vera) == []
