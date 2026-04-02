"""Compliance export — generates JSON evidence package."""

import json
from datetime import datetime, timezone

from sqlmodel import Session, select

from backend.app.models.eval_result import EvalResult
from backend.app.models.incident import Incident
from backend.app.models.audit_log import AuditLog


def generate_compliance_export(session: Session, start_date: datetime, end_date: datetime) -> dict:
    """Generate JSON compliance evidence package."""
    evals = session.exec(
        select(EvalResult).where(
            EvalResult.timestamp >= start_date,
            EvalResult.timestamp <= end_date,
        )
    ).all()

    incidents = session.exec(
        select(Incident).where(
            Incident.created_at >= start_date,
            Incident.created_at <= end_date,
        )
    ).all()

    audit_entries = session.exec(
        select(AuditLog).where(
            AuditLog.timestamp >= start_date,
            AuditLog.timestamp <= end_date,
        )
    ).all()

    return {
        "export_metadata": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
            },
            "generated_by": "AI Ops Control Room v1.0",
        },
        "evaluation_summaries": [
            {
                "id": e.id,
                "service_id": e.service_id,
                "eval_type": e.eval_type,
                "score": e.score,
                "drift_flag": e.drift_flag,
                "triggered_by": e.triggered_by,
                "timestamp": e.timestamp.isoformat(),
            }
            for e in evals
        ],
        "incidents": [
            {
                "id": i.id,
                "service_id": i.service_id,
                "title": i.title,
                "severity": i.severity,
                "status": i.status,
                "human_approved": i.human_approved,
                "timeline": i.timeline,
                "maintenance_plan": json.loads(i.maintenance_plan_json) if i.maintenance_plan_json else None,
                "created_at": i.created_at.isoformat(),
            }
            for i in incidents
        ],
        "maintenance_actions": [
            {
                "incident_id": i.id,
                "incident_title": i.title,
                "plan": json.loads(i.maintenance_plan_json),
                "created_at": i.created_at.isoformat(),
            }
            for i in incidents
            if i.maintenance_plan_json
        ],
        "audit_log": [
            {
                "id": a.id,
                "username": a.username,
                "action": a.action,
                "target_table": a.target_table,
                "timestamp": a.timestamp.isoformat(),
            }
            for a in audit_entries
        ],
    }
