"""Telemetry generator — produces simulated metrics for demo purposes."""

import random
from datetime import datetime, timezone

from sqlmodel import Session, select

from backend.app.models.metric import Metric
from backend.app.models.eval_result import EvalResult


def generate_metrics(service_id: int, session: Session, inject_drift: bool = False) -> Metric:
    """Generate realistic simulated metrics.

    C5: normal latency 200-3000ms, incident latency 3000-8000ms
    M6: includes containment_rate as 4th metric
    M9: quality_score linked to last eval result
    """
    # M9: Try to link quality_score to last eval result
    last_eval = session.exec(
        select(EvalResult)
        .where(EvalResult.service_id == service_id)
        .order_by(EvalResult.timestamp.desc())  # type: ignore[union-attr]
    ).first()

    base_quality = last_eval.score if last_eval else random.uniform(0.75, 0.98)

    if inject_drift:
        return Metric(
            service_id=service_id,
            latency_ms=round(random.uniform(3000, 8000), 1),  # C5: incident range
            error_rate=round(random.uniform(0.05, 0.15), 4),
            quality_score=round(random.uniform(0.3, 0.5), 4),
            containment_rate=round(random.uniform(0.4, 0.6), 4),  # M6
            request_count=random.randint(10, 100),
            timestamp=datetime.now(timezone.utc),
        )

    return Metric(
        service_id=service_id,
        latency_ms=round(random.uniform(200, 3000), 1),  # C5: normal range
        error_rate=round(random.uniform(0.0, 0.03), 4),
        quality_score=round(base_quality + random.uniform(-0.05, 0.05), 4),
        containment_rate=round(random.uniform(0.78, 0.95), 4),  # M6
        request_count=random.randint(50, 500),
        timestamp=datetime.now(timezone.utc),
    )
