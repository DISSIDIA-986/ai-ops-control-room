"""Integration test — full incident lifecycle."""

import json
from datetime import datetime, timezone

from backend.app.models.eval_result import EvalResult


def test_full_incident_workflow(client, admin_headers, seed_service, session):
    """Create service → eval drift → create incident → approve summary."""

    # 1. Eval result with drift
    eval_result = EvalResult(
        service_id=seed_service.id,
        eval_type="factuality",
        score=0.45,
        details_json=json.dumps([{"question": "test", "score": 0.45}]),
        drift_flag=True,
        triggered_by="scheduled",
        timestamp=datetime.now(timezone.utc),
    )
    session.add(eval_result)
    session.commit()

    # 2. Verify drift detected
    response = client.get(
        f"/api/services/{seed_service.id}/evaluations/drift",
        headers=admin_headers,
    )
    assert response.json()["drift_detected"] is True

    # 3. Create incident
    response = client.post(
        "/api/incidents/",
        json={
            "service_id": seed_service.id,
            "severity": "high",
            "title": "Quality drift detected",
            "symptoms": "Factuality score dropped to 0.45",
        },
        headers=admin_headers,
    )
    assert response.status_code == 200
    incident_id = response.json()["id"]

    # 4. Update checklist
    response = client.put(
        f"/api/incidents/{incident_id}",
        json={"checklist_json": {"prompt_or_system_message_changed": True}},
        headers=admin_headers,
    )
    assert response.status_code == 200

    # 5. Approve summary (skip generate since no LLM in test)
    response = client.post(
        f"/api/incidents/{incident_id}/approve-summary",
        json={"summary": "Quality drift due to prompt change.", "root_causes": "Prompt modification"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Summary approved and saved"

    # 6. Verify incident updated
    response = client.get(f"/api/incidents/{incident_id}", headers=admin_headers)
    data = response.json()
    assert data["human_approved"] is True
    assert "prompt change" in data["llm_summary"]
