"""Governance router — audit log and compliance export."""

from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlmodel import Session, select, or_

from backend.app.database import get_session
from backend.app.deps.auth import get_current_user
from backend.app.deps.rbac import require_role
from backend.app.models.user import User
from backend.app.models.audit_log import AuditLog, AuditLogRead
from backend.app.services.compliance import generate_compliance_export

router = APIRouter(prefix="/api/governance", tags=["governance"])


@router.get("/audit-log", response_model=list[AuditLogRead])
def get_audit_log(
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
    action: str | None = Query(default=None),
    search: str | None = Query(default=None, description="Search in username or target"),
    start_date: datetime | None = Query(default=None, description="Filter from this date (ISO format)"),
    end_date: datetime | None = Query(default=None, description="Filter until this date (ISO format)"),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_role(["admin"])),
):
    """Query audit log with filters (admin only, M5: pagination)."""
    query = select(AuditLog).order_by(AuditLog.timestamp.desc())  # type: ignore[union-attr]
    
    if action:
        query = query.where(AuditLog.action == action)
    
    if search:
        search_lower = f"%{search.lower()}%"
        query = query.where(
            or_(
                AuditLog.username.ilike(search_lower),
                AuditLog.target_table.ilike(search_lower),
            )
        )
    
    if start_date:
        query = query.where(AuditLog.timestamp >= start_date)
    
    if end_date:
        query = query.where(AuditLog.timestamp <= end_date)
    
    entries = session.exec(query.offset(offset).limit(limit)).all()
    return entries


@router.get("/export")
def export_compliance(
    days: int = Query(default=30, le=365),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_role(["admin"])),
):
    """Export compliance evidence package as JSON (admin only)."""
    end_date = datetime.now(timezone.utc)
    start_date = end_date - timedelta(days=days)
    export = generate_compliance_export(session, start_date, end_date)
    return JSONResponse(content=export)
