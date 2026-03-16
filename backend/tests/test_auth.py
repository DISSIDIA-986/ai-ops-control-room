"""Test auth — login valid/invalid."""


def test_login_valid(client, seed_users):
    response = client.post("/api/auth/login", json={"username": "admin", "password": "adminpass"})
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["user"]["role"] == "admin"


def test_login_invalid(client, seed_users):
    response = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert response.status_code == 401


def test_get_me(client, admin_headers):
    response = client.get("/api/auth/me", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["username"] == "admin"


def test_unauthorized_without_token(client):
    response = client.get("/api/auth/me")
    assert response.status_code in (401, 403)  # No bearer token
