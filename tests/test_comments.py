from app import comments
from app.db import paginate, session_factory
from app.models import Comment


async def test_comments(api, team, task_path):
    (_, anna), (b, boris), _ = team
    url = task_path + "/comments"
    for text in ["  ", "я" * 2001, "x\x00y"]:
        await api("POST", url, anna, 422, json={"text": text})
    await api("GET", url + "?page=0", anna, 422)
    first = await api("POST", url, boris, 201, json={"text": " Готово "})
    assert first["author_id"] == b and first["text"] == "Готово"
    assert first["updated_at"] is None
    second = await api("POST", url, anna, 201, json={"text": "я" * 2000})
    page = await api("GET", url + "?size=1&page=2", boris)
    assert page["total"] == 2 and page["items"] == [second]

    path = f"/comments/{first['id']}"
    await api("PATCH", path, boris, 422, json={"text": ""})
    assert await api("PATCH", path, boris, json={"text": "Готово"}) == first
    edited = await api("PATCH", path, boris, json={"text": "На проверке"})
    assert edited["updated_at"] and edited["text"] == "На проверке"
    assert (await api("GET", url, anna))["items"] == [edited, second]
    await api("DELETE", path, boris, 204)
    await api("DELETE", path, boris, 404)
    await api("DELETE", task_path, anna, 204)
    async with session_factory() as db:
        assert await db.get(Comment, second["id"]) is None


async def test_comment_permissions(api, team, task_path):
    (_, anna), (_, boris), (_, vera) = team
    url = task_path + "/comments"
    data = {"text": "Проверяю"}
    comment = await api("POST", url, boris, 201, json=data)
    path = f"/comments/{comment['id']}"
    await api("PATCH", path, anna, 403, json=data)
    await api("DELETE", path, anna, 403)
    await api("PATCH", task_path, anna, json={"member_ids": []})
    for user in [boris, vera]:
        await api("GET", url, user, 404)
        await api("POST", url, user, 404, json=data)
        await api("PATCH", path, user, 404, json=data)
        await api("DELETE", path, user, 404)
    assert (await api("GET", url, anna))["items"] == [comment]


async def test_removal_during_read(api, team, task_path, monkeypatch):
    (_, anna), (_, boris), _ = team
    url = task_path + "/comments"

    async def remove_before_page(db, query, params):
        await api("PATCH", task_path, anna, json={"member_ids": []})
        await api("POST", url, anna, 201, json={"text": "Новая версия"})
        return await paginate(db, query, params)

    monkeypatch.setattr(comments, "paginate", remove_before_page)
    page = await api("GET", url, boris)
    assert page["total"] == 0 and page["items"] == []
