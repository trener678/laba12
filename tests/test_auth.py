from fastapi.testclient import TestClient

from library_app.models import Role
from library_app.security import hash_password, verify_password


def test_first_registered_user_becomes_admin_and_can_login(client: TestClient):
    response = client.post(
        "/api/auth/register",
        json={"email": "ADMIN@Example.com", "full_name": "Admin User", "password": "password123"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["role"] == Role.admin
    assert body["access_token"]

    login = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "password123"})
    assert login.status_code == 200
    assert login.json()["role"] == Role.admin


def test_second_registered_user_is_reader_and_cannot_open_admin_panel(client: TestClient, admin_headers: dict[str, str]):
    response = client.post(
        "/api/auth/register",
        json={"email": "reader@example.com", "full_name": "Reader User", "password": "password123"},
    )
    token = response.json()["access_token"]

    users = client.get("/api/admin/users", headers={"Authorization": f"Bearer {token}"})

    assert response.json()["role"] == Role.reader
    assert users.status_code == 403


def test_admin_can_promote_user(client: TestClient, admin_headers: dict[str, str], reader_headers: dict[str, str]):
    users = client.get("/api/admin/users", headers=admin_headers).json()
    reader_id = next(user["id"] for user in users if user["email"] == "reader@example.com")

    response = client.post(f"/api/auth/promote/{reader_id}?role=librarian", headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["role"] == Role.librarian


def test_invalid_login_and_token_are_rejected(client: TestClient, admin_headers: dict[str, str]):
    bad_login = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "wrongpass"})
    bad_token = client.get("/api/admin/users", headers={"Authorization": "Bearer broken-token"})

    assert bad_login.status_code == 401
    assert bad_token.status_code == 401


def test_password_hashing_uses_salt_and_constant_time_verification():
    first = hash_password("password123")
    second = hash_password("password123")

    assert first != second
    assert verify_password("password123", first)
    assert not verify_password("wrongpass", first)
    assert not verify_password("password123", "legacy-hash")
