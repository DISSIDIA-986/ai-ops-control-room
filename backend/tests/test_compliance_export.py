"""Test compliance export — maintenance actions included."""

import json


def test_export_includes_maintenance_actions(client, admin_headers, seed_service):
    """Export should include maintenance_actions section with plan data."""
    # Create incident
    response = client.post(
        "/api/incidents/",
        json={
            "service_id": seed_service.id,
            "severity": "high",
            "title": "Quality drift",
            "symptoms": "Score below threshold",
            "timeline": "2:00 PM - Drift detected",
        },
        headers=admin_headers,
    )
    assert response.status_code == 200
    incident_id = response.json()["id"]

    # Save maintenance plan
    plan = {
        "description": "Revert prompt to v1.2",
        "risk_level": "medium",
        "rollback_plan": "Redeploy previous version",
        "validation_steps": ["Run eval", "Check latency"],
        "scheduled_date": "2026-04-05",
        "human_approved": True,
    }
    response = client.put(
        f"/api/incidents/{incident_id}",
        json={"maintenance_plan_json": plan},
        headers=admin_headers,
    )
    assert response.status_code == 200

    # Export compliance evidence
    response = client.get("/api/governance/export?days=30", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()

    # Verify maintenance_actions section exists
    assert "maintenance_actions" in data
    assert len(data["maintenance_actions"]) >= 1

    action = data["maintenance_actions"][0]
    assert action["incident_id"] == incident_id
    assert action["incident_title"] == "Quality drift"
    assert action["plan"]["description"] == "Revert prompt to v1.2"
    assert action["plan"]["human_approved"] is True

    # Verify incidents section includes timeline and maintenance_plan
    incident = next(i for i in data["incidents"] if i["id"] == incident_id)
    assert incident["timeline"] == "2:00 PM - Drift detected"
    assert incident["maintenance_plan"]["risk_level"] == "medium"
