"""Metrics router — time-series metrics for monitoring dashboard."""

from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from backend.app.database import get_session
from backend.app.deps.auth import get_current_user
from backend.app.models.user import User
from backend.app.models.metric import Metric, MetricRead

router = APIRouter(prefix="/api/services/{service_id}/metrics", tags=["metrics"])


@router.get("/", response_model=list[MetricRead])
def get_metrics(
    service_id: int,
    hours: int = Query(default=24, le=168),
    limit: int = Query(default=50, le=500),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get metrics for a service within a time range (M5: pagination)."""
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    metrics = session.exec(
        select(Metric)
        .where(Metric.service_id == service_id, Metric.timestamp >= since)
        .order_by(Metric.timestamp.desc())  # type: ignore[union-attr]
        .offset(offset)
        .limit(limit)
    ).all()
    return metrics
