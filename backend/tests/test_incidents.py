"""Test incidents — status transitions."""


def test_incident_status_transition(client, admin_headers, seed_service):
    # Create incident
    response = client.post(
        "/api/incidents/",
        json={
            "service_id": seed_service.id,
            "severity": "high",
            "title": "Quality drift detected",
            "symptoms": "Score dropped below threshold",
        },
        headers=admin_headers,
    )
    assert response.status_code == 200
    incident_id = response.json()["id"]
    assert response.json()["status"] == "open"

    # Transition to investigating
    response = client.put(
        f"/api/incidents/{incident_id}",
        json={"status": "investigating"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "investigating"

    # Transition to resolved
    response = client.put(
        f"/api/incidents/{incident_id}",
        json={"status": "resolved"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "resolved"


def test_update_checklist(client, admin_headers, seed_service):
    # Create
    response = client.post(
        "/api/incidents/",
        json={
            "service_id": seed_service.id,
            "severity": "medium",
            "title": "Test checklist",
            "symptoms": "Testing",
        },
        headers=admin_headers,
    )
    incident_id = response.json()["id"]

    # Update checklist
    response = client.put(
        f"/api/incidents/{incident_id}",
        json={"checklist_json": {"data_quality_issue": True, "model_updated_or_swapped": True}},
        headers=admin_headers,
    )
    assert response.status_code == 200
