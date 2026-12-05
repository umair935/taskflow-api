from app.security import create_access_token

from .conftest import login, register


def test_register_and_login(client):
    user = register(client, "Alice@Example.com", "Alice")
    assert user["email"] == "alice@example.com"
    assert user["role"] == "admin"  # first account
    headers = login(client, "alice@example.com")
    me = client.get("/auth/me", headers=headers).json()
    assert me["name"] == "Alice"
    assert "password_hash" not in me


def test_later_accounts_are_regular_users(client, alice):
    assert register(client, "bob@example.com")["role"] == "user"


def test_duplicate_email(client, alice):
    r = client.post("/auth/register", json={"email": "ALICE@example.com", "name": "A", "password": "password123"})
    assert r.status_code == 409


def test_validation(client):
    r = client.post("/auth/register", json={"email": "not-an-email", "name": "", "password": "short"})
    assert r.status_code == 422
    fields = {e["loc"][-1] for e in r.json()["detail"]}
    assert fields == {"email", "name", "password"}


def test_wrong_password_and_unknown_email(client, alice):
    assert client.post("/auth/login", data={"username": "alice@example.com", "password": "nope"}).status_code == 401
    assert client.post("/auth/login", data={"username": "ghost@example.com", "password": "nope"}).status_code == 401


def test_protected_routes_need_a_valid_token(client, alice):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
    token, _ = create_access_token(9999, "user")  # valid signature, user does not exist
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_only_admins_list_users(client, alice, bob):
    _, admin_headers = alice
    _, user_headers = bob
    assert client.get("/users", headers=user_headers).status_code == 403
    page = client.get("/users", headers=admin_headers).json()
    assert page["total"] == 2
    assert [u["email"] for u in page["items"]] == ["alice@example.com", "bob@example.com"]


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}
