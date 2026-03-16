"""Test service registry — CRUD + soft-delete."""


def test_create_and_read_service(client, admin_headers):
    # Create
    response = client.post(
        "/api/services/",
        json={
            "name": "new-chatbot",
            "owner": "Team A",
            "environment": "dev",
            "model_name": "qwen3.5:4b",
            "sensitivity": "internal",
            "endpoint_url": "http://localhost:11434/v1",
        },
        headers=admin_headers,
    )
    assert response.status_code == 200
    service_id = response.json()["id"]

    # Read
    response = client.get(f"/api/services/{service_id}", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "new-chatbot"


def test_list_services(client, admin_headers, seed_service):
    response = client.get("/api/services/", headers=admin_headers)
    assert response.status_code == 200
    assert len(response.json()) >= 1


def test_soft_delete(client, admin_headers, seed_service):
    # Delete
    response = client.delete(f"/api/services/{seed_service.id}", headers=admin_headers)
    assert response.status_code == 200

    # Should not appear in list
    response = client.get("/api/services/", headers=admin_headers)
    ids = [s["id"] for s in response.json()]
    assert seed_service.id not in ids


def test_viewer_cannot_create(client, viewer_headers):
    response = client.post(
        "/api/services/",
        json={
            "name": "blocked",
            "owner": "nobody",
            "environment": "dev",
            "model_name": "test",
            "sensitivity": "public",
            "endpoint_url": "http://localhost",
        },
        headers=viewer_headers,
    )
    assert response.status_code == 403
