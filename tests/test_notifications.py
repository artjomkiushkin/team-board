async def test_task_notifications(api, team, task_path):
    (a, anna), (b, boris), (v, vera) = team

    async def inbox(user):
        return (await api("GET", "/notifications", user))["items"]

    same = {"status": "planned", "member_ids": [b, a]}
    await api("PATCH", task_path, anna, json=same)
    await api("PATCH", task_path, vera, 404, json={"status": "done"})
    assert not await inbox(anna) and not await inbox(vera)
    (assigned,) = await inbox(boris)
    assert f"/tasks/{assigned['task_id']}" == task_path
    assert "Назначена" in assigned["message"]

    await api("PATCH", task_path, boris, json={"status": "in_progress"})
    (status,) = await inbox(anna)
    assert "В работе" in status["message"]
    assert await inbox(boris) == [assigned]

    changes = {"member_ids": [v], "status": "done", "title": "Форма"}
    await api("PATCH", task_path, anna, json=changes)
    removed, previous = await inbox(boris)
    assert previous == assigned and "Отменено" in removed["message"]
    assert "Форма" not in removed["message"]
    await api("GET", task_path, boris, 404)
    (added,) = await inbox(vera)
    assert "Назначена" in added["message"] and "Форма" in added["message"]

    await api("PATCH", task_path, anna, json={"type": "feature"})
    changed, previous = await inbox(vera)
    assert "Изменена" in changed["message"] and previous == added
    await api("DELETE", task_path, anna, 204)
    history = await inbox(vera)
    assert "Удалена" in history[0]["message"]
    assert all(item["task_id"] is None for item in history)
    assert len(await inbox(boris)) == 2


async def test_read_notifications(api, team, task_path):
    (_, anna), (_, boris), _ = team
    url = "/notifications"
    unread = url + "?unread_only=true"
    for user in [anna, boris]:
        await api(
            "POST", task_path + "/comments", user, 201, json={"text": "Да"}
        )
    await api("GET", url + "?size=0", boris, 422)
    page = await api("GET", unread + "&size=1", boris)
    assert page["total"] == 2
    (latest,) = page["items"]
    assert "комментарий" in latest["message"] and latest["read_at"] is None
    path = f"{url}/{latest['id']}/read"
    await api("PATCH", path, anna, 404)
    await api("PATCH", path, boris, 204)
    read, other = (await api("GET", url, boris))["items"]
    assert read["read_at"] and read["id"] == latest["id"]
    assert (await api("GET", unread, boris))["items"] == [other]
    await api("PATCH", path, boris, 204)
    await api("PATCH", url + "/read-all", boris, 204)
    assert (await api("GET", unread, boris))["total"] == 0
    assert (await api("GET", url, boris))["items"][0] == read
    assert (await api("GET", unread, anna))["total"] == 1
