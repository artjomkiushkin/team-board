from datetime import datetime
from secrets import token_hex
from zoneinfo import ZoneInfo

from httpx import Client


def register(api: Client, name: str) -> tuple[str, dict, str]:
    login = "user_" + token_hex(6)
    credentials = {"login": login, "password": token_hex(12)}
    profile = {**credentials, "first_name": name, "last_name": "Иванова"}
    registered = api.post("/auth/register", json=profile)
    assert registered.status_code == 201
    response = api.post("/auth/login", json=credentials)
    tokens = response.raise_for_status().json()
    headers = {"Authorization": "Bearer " + tokens["access_token"]}
    return login, headers, tokens["refresh_token"]


def create_task(api: Client, author: dict, logins: list[str]) -> dict:
    members = []
    for login in logins:
        response = api.get("/users", params={"login": login}, headers=author)
        members.append(response.raise_for_status().json()["id"])

    data = {"title": "Исправить поиск", "type": "bug", "member_ids": members}
    created = api.post("/tasks", headers=author, json=data)
    assert created.status_code == 201
    task = created.json()
    assert task["status"] == "planned" and task["member_ids"] == members
    return task


def check_filters(api: Client, author: dict, task: dict) -> None:
    created_at = datetime.fromisoformat(task["created_at"])
    day = created_at.astimezone(ZoneInfo("Europe/Moscow")).date()
    filters = {
        "type": "bug",
        "author_id": task["author_id"],
        "date": day,
        "status": "done",
    }
    page = api.get("/tasks", headers=author, params=filters).json()
    assert page["total"] == 1 and page["items"][0]["id"] == task["id"]


def check_discussion(api: Client, path: str, anna: dict, boris: dict):
    unread = "/notifications?unread_only=true"
    (notice,) = api.get(unread, headers=boris).json()["items"]
    assert f"/tasks/{notice['task_id']}" == path
    read = f"/notifications/{notice['id']}/read"
    response = api.patch(read, headers=boris)
    assert response.status_code == 204
    page = api.get(unread, headers=boris).json()
    assert page["total"] == 0

    comments = path + "/comments"
    data = {"text": "Проверяю поиск"}
    response = api.post(comments, headers=boris, json=data)
    assert response.status_code == 201
    page = api.get(comments, headers=anna).json()
    assert page["items"] == [response.json()]
    (notice,) = api.get(unread, headers=anna).json()["items"]
    assert "комментарий" in notice["message"]


def check_board(api: Client) -> None:
    _, anna, refresh = register(api, "Анна")
    login_b, boris, _ = register(api, "Борис")
    login_v, vera, _ = register(api, "Вера")
    task = create_task(api, anna, [login_b, login_v])
    path = f"/tasks/{task['id']}"
    response = api.get(path, headers=boris)
    assert response.json() == task
    response = api.delete(path, headers=boris)
    assert response.status_code == 403
    check_discussion(api, path, anna, boris)
    change = api.patch(path, headers=boris, json={"status": "in_progress"})
    assert change.status_code == 200
    board = api.get("/board", headers=vera).json()
    assert board["in_progress"][0]["id"] == task["id"]
    api.patch(path, headers=vera, json={"status": "done"}).raise_for_status()

    token = api.post("/auth/refresh", json={"refresh_token": refresh})
    assert token.status_code == 200
    anna = {"Authorization": "Bearer " + token.json()["access_token"]}
    check_filters(api, anna, task)
    for headers in [anna, boris, vera]:
        stats = api.get("/stats", headers=headers).json()
        assert stats["done"] == 1

    response = api.delete(path, headers=anna)
    assert response.status_code == 204
    response = api.get(path, headers=boris)
    assert response.status_code == 404
    stats = api.get("/stats", headers=anna).json()
    assert stats["done"] == 0


if __name__ == "__main__":
    with Client(base_url="http://127.0.0.1:8000", timeout=10) as client:
        check_board(client)
    print("Задача, комментарии, уведомления и статистика проверены.")
