"""Test factuality scoring logic (unit test — no LLM calls)."""

import json
from datetime import datetime, timezone

from backend.app.models.eval_result import EvalResult


def test_factuality_scoring_stored(client, admin_headers, seed_service, session):
    """Verify eval results can be stored and retrieved with drift flag."""
    # Directly create an eval result in DB
    eval_result = EvalResult(
        service_id=seed_service.id,
        eval_type="factuality",
        score=0.45,
        details_json=json.dumps([{"question": "test", "score": 0.45}]),
        drift_flag=True,
        triggered_by="manual",
        timestamp=datetime.now(timezone.utc),
    )
    session.add(eval_result)
    session.commit()

    # Retrieve via API
    response = client.get(
        f"/api/services/{seed_service.id}/evaluations/",
        headers=admin_headers,
    )
    assert response.status_code == 200
    results = response.json()
    assert len(results) >= 1
    assert results[0]["drift_flag"] is True
    assert results[0]["score"] == 0.45


def test_drift_status(client, admin_headers, seed_service, session):
    """Verify drift endpoint returns correct status."""
    eval_result = EvalResult(
        service_id=seed_service.id,
        eval_type="factuality",
        score=0.55,
        drift_flag=True,
        triggered_by="scheduled",
        timestamp=datetime.now(timezone.utc),
    )
    session.add(eval_result)
    session.commit()

    response = client.get(
        f"/api/services/{seed_service.id}/evaluations/drift",
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["drift_detected"] is True
