"""Integration test — eval + drift detection."""

import json
from datetime import datetime, timezone

from backend.app.models.eval_result import EvalResult
from backend.app.config import settings


def test_eval_drift_detection(client, admin_headers, seed_service, session):
    """Store eval → check drift → verify threshold logic."""

    # Score above threshold — no drift
    passing = EvalResult(
        service_id=seed_service.id,
        eval_type="factuality",
        score=0.85,
        details_json=json.dumps({"note": "passing"}),
        drift_flag=False,
        triggered_by="manual",
        timestamp=datetime.now(timezone.utc),
    )
    session.add(passing)
    session.commit()

    response = client.get(
        f"/api/services/{seed_service.id}/evaluations/drift",
        headers=admin_headers,
    )
    assert response.json()["drift_detected"] is False

    # Score below threshold — drift
    failing = EvalResult(
        service_id=seed_service.id,
        eval_type="factuality",
        score=0.45,
        details_json=json.dumps({"note": "failing"}),
        drift_flag=True,
        triggered_by="scheduled",
        timestamp=datetime.now(timezone.utc),
    )
    session.add(failing)
    session.commit()

    response = client.get(
        f"/api/services/{seed_service.id}/evaluations/drift",
        headers=admin_headers,
    )
    assert response.json()["drift_detected"] is True
    assert response.json()["threshold"] == settings.EVAL_DRIFT_THRESHOLD
