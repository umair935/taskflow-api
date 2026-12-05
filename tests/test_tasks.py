import pytest

from .test_projects import make_project


@pytest.fixture
def project(client, bob, carol):
    _, bob_h = bob
    p = make_project(client, bob_h)
    client.post(f"/projects/{p['id']}/members", json={"email": "carol@example.com"}, headers=bob_h)
    return p


def test_task_lifecycle(client, bob, carol, project):
    _, bob_h = bob
    carol_user, carol_h = carol
    url = f"/projects/{project['id']}/tasks"
    r = client.post(url, json={"title": "Write landing copy", "priority": "high", "due_date": "2026-12-20",
                               "assignee_id": carol_user["id"]}, headers=bob_h)
    assert r.status_code == 201, r.text
    task = r.json()
    assert task["status"] == "todo"

    r = client.patch(f"{url}/{task['id']}", json={"status": "done"}, headers=carol_h)
    assert r.json()["status"] == "done"
    assert r.json()["priority"] == "high"

    assert client.delete(f"{url}/{task['id']}", headers=carol_h).status_code == 204
    assert client.get(f"{url}/{task['id']}", headers=bob_h).status_code == 404


def test_assignee_must_be_in_the_project(client, alice, bob, project):
    alice_user, _ = alice
    _, bob_h = bob
    r = client.post(f"/projects/{project['id']}/tasks", json={"title": "x", "assignee_id": alice_user["id"]},
                    headers=bob_h)
    assert r.status_code == 422


def test_filters_search_and_sort(client, bob, project):
    _, h = bob
    url = f"/projects/{project['id']}/tasks"
    for title, status, priority, due in [
        ("Fix login bug", "in_progress", "high", "2026-12-10"),
        ("Update docs", "todo", "low", "2026-12-30"),
        ("Login page copy", "todo", "medium", None),
    ]:
        client.post(url, json={"title": title, "status": status, "priority": priority, "due_date": due}, headers=h)

    def titles(query):
        return [t["title"] for t in client.get(f"{url}{query}", headers=h).json()["items"]]

    assert titles("?status=todo&sort=created_at") == ["Update docs", "Login page copy"]
    assert titles("?priority=high") == ["Fix login bug"]
    assert titles("?q=LOGIN&sort=created_at") == ["Fix login bug", "Login page copy"]
    assert titles("?due_before=2026-12-15") == ["Fix login bug"]
    assert client.get(f"{url}?sort=title", headers=h).status_code == 422


def test_tasks_are_scoped_to_their_project(client, bob, carol, project):
    _, bob_h = bob
    _, carol_h = carol
    other = make_project(client, carol_h, "Carol's own")
    t = client.post(f"/projects/{other['id']}/tasks", json={"title": "private"}, headers=carol_h).json()
    # same task id through a different project is not found
    assert client.get(f"/projects/{project['id']}/tasks/{t['id']}", headers=bob_h).status_code == 404
    assert client.get(f"/projects/{other['id']}/tasks", headers=bob_h).status_code == 404
