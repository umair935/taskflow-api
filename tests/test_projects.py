def make_project(client, headers, name="Website relaunch"):
    r = client.post("/projects", json={"name": name, "description": "Q1 work"}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_owner_can_manage_project(client, bob):
    _, h = bob
    p = make_project(client, h)
    assert client.get(f"/projects/{p['id']}", headers=h).json()["name"] == "Website relaunch"
    r = client.patch(f"/projects/{p['id']}", json={"name": "Relaunch"}, headers=h)
    assert r.json()["name"] == "Relaunch"
    assert r.json()["description"] == "Q1 work"
    assert client.delete(f"/projects/{p['id']}", headers=h).status_code == 204
    assert client.get(f"/projects/{p['id']}", headers=h).status_code == 404


def test_outsiders_cannot_see_projects(client, bob, carol):
    _, bob_h = bob
    _, carol_h = carol
    p = make_project(client, bob_h)
    assert client.get(f"/projects/{p['id']}", headers=carol_h).status_code == 404
    assert client.get("/projects", headers=carol_h).json()["total"] == 0


def test_members_see_but_cannot_rename_or_delete(client, bob, carol):
    _, bob_h = bob
    carol_user, carol_h = carol
    p = make_project(client, bob_h)
    r = client.post(f"/projects/{p['id']}/members", json={"email": "carol@example.com"}, headers=bob_h)
    assert r.status_code == 201
    assert client.get("/projects", headers=carol_h).json()["total"] == 1
    assert client.patch(f"/projects/{p['id']}", json={"name": "x"}, headers=carol_h).status_code == 403
    assert client.delete(f"/projects/{p['id']}", headers=carol_h).status_code == 403
    members = client.get(f"/projects/{p['id']}/members", headers=carol_h).json()
    assert {m["email"] for m in members} == {"bob@example.com", "carol@example.com"}
    # a member can leave
    assert client.delete(f"/projects/{p['id']}/members/{carol_user['id']}", headers=carol_h).status_code == 204
    assert client.get(f"/projects/{p['id']}", headers=carol_h).status_code == 404


def test_member_errors(client, bob, carol):
    _, bob_h = bob
    p = make_project(client, bob_h)
    url = f"/projects/{p['id']}/members"
    assert client.post(url, json={"email": "nobody@example.com"}, headers=bob_h).status_code == 404
    assert client.post(url, json={"email": "bob@example.com"}, headers=bob_h).status_code == 409
    client.post(url, json={"email": "carol@example.com"}, headers=bob_h)
    assert client.post(url, json={"email": "carol@example.com"}, headers=bob_h).status_code == 409


def test_admin_can_see_any_project(client, alice, bob):
    _, admin_h = alice
    _, bob_h = bob
    p = make_project(client, bob_h)
    assert client.get(f"/projects/{p['id']}", headers=admin_h).status_code == 200


def test_pagination(client, bob):
    _, h = bob
    for i in range(5):
        make_project(client, h, f"P{i}")
    page = client.get("/projects?limit=2&offset=2", headers=h).json()
    assert page["total"] == 5
    assert [p["name"] for p in page["items"]] == ["P2", "P1"]
