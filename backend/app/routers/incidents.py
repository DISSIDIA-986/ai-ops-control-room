"""Incidents router — CRUD, LLM summary generation, approval."""

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlmodel import Session, select

from backend.app.database import get_session
from backend.app.deps.auth import get_current_user
from backend.app.deps.rbac import require_role
from backend.app.models.user import User
from backend.app.models.service import Service
from backend.app.models.incident import Incident, IncidentCreate, IncidentRead, ApproveSummaryRequest
from backend.app.models.audit_log import AuditLog
from backend.app.llm import client as llm_client

router = APIRouter(prefix="/api/incidents", tags=["incidents"])

# M7: 7-item troubleshooting checklist
CHECKLIST_TEMPLATE = {
    "data_quality_issue": False,
    "prompt_or_system_message_changed": False,
    "model_updated_or_swapped": False,
    "infrastructure_problem": False,
    "safety_policy_violation": False,
    "knowledge_base_changed": False,  # M7
    "upstream_api_failure": False,  # M7
}


@router.get("/", response_model=list[IncidentRead])
def list_incidents(
    limit: int = Query(default=50, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List all incidents (M5: pagination)."""
    incidents = session.exec(
        select(Incident)
        .order_by(Incident.created_at.desc())  # type: ignore[union-attr]
        .offset(offset)
        .limit(limit)
    ).all()
    return incidents


@router.post("/", response_model=IncidentRead)
def create_incident(
    incident: IncidentCreate,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_role(["admin", "maintainer"])),
):
    db_incident = Incident(
        **incident.model_dump(),
        created_by=current_user.id,
        checklist_json=json.dumps(CHECKLIST_TEMPLATE),
    )
    session.add(db_incident)
    session.commit()
    session.refresh(db_incident)

    # Set request.state for audit middleware
    request.state.user_id = current_user.id
    request.state.username = current_user.username

    return db_incident


@router.get("/{incident_id}", response_model=IncidentRead)
def get_incident(
    incident_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    incident = session.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident


@router.put("/{incident_id}", response_model=IncidentRead)
def update_incident(
    incident_id: int,
    update: dict,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_role(["admin", "maintainer"])),
):
    """Update incident fields (checklist, status, maintenance plan)."""
    incident = session.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    allowed_fields = {"checklist_json", "status", "maintenance_plan_json", "severity", "symptoms", "timeline"}
    for key, value in update.items():
        if key in allowed_fields:
            if key in ("checklist_json", "maintenance_plan_json") and isinstance(value, dict):
                value = json.dumps(value)
            setattr(incident, key, value)

    incident.updated_at = datetime.now(timezone.utc)
    session.add(incident)
    session.commit()
    session.refresh(incident)

    request.state.user_id = current_user.id
    request.state.username = current_user.username

    return incident


@router.post("/{incident_id}/generate-summary")
def generate_summary(
    incident_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_role(["admin", "maintainer"])),
):
    """Generate LLM draft summary — NOT saved until approved."""
    incident = session.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    service = session.get(Service, incident.service_id)
    checklist = json.loads(incident.checklist_json or "{}")

    checklist_lines = []
    for key, value in checklist.items():
        status = "YES" if value else "NO"
        label = key.replace("_", " ").title()
        checklist_lines.append(f"- {label}: {status}")

    try:
        result = llm_client.generate_summary(
            symptoms=incident.symptoms,
            checklist_summary="\n".join(checklist_lines),
            service_name=service.name if service else "Unknown",
            severity=incident.severity,
        )
        return {"draft_summary": result, "incident_id": incident_id}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"LLM service unavailable: {e}")


@router.post("/{incident_id}/approve-summary")
def approve_summary(
    incident_id: int,
    body: ApproveSummaryRequest,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_role(["admin", "maintainer"])),
):
    """Human-in-the-loop: save LLM summary after approval."""
    incident = session.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    incident.llm_summary = body.summary
    incident.llm_root_cause = body.root_causes
    incident.human_approved = True
    incident.approved_by = current_user.id
    incident.updated_at = datetime.now(timezone.utc)
    session.add(incident)

    # Record explicit audit entry for approval
    audit = AuditLog(
        user_id=current_user.id,
        username=current_user.username,
        action="approve",
        target_table="incidents",
        target_id=incident_id,
        details=json.dumps({"summary_length": len(body.summary)}),
        timestamp=datetime.now(timezone.utc),
    )
    session.add(audit)
    session.commit()

    request.state.user_id = current_user.id
    request.state.username = current_user.username

    return {"message": "Summary approved and saved", "incident_id": incident_id}
