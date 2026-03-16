"""Service Registry router — CRUD + test connection."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from backend.app.database import get_session
from backend.app.deps.auth import get_current_user
from backend.app.deps.rbac import require_role
from backend.app.models.user import User
from backend.app.models.service import Service, ServiceCreate, ServiceRead, TestConnectionResult
from backend.app.llm import client as llm_client

router = APIRouter(prefix="/api/services", tags=["services"])


@router.get("/", response_model=list[ServiceRead])
def list_services(
    limit: int = Query(default=50, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List all services (M4: excludes soft-deleted, M5: pagination)."""
    services = session.exec(
        select(Service)
        .where(Service.is_deleted == False)  # noqa: E712
        .offset(offset)
        .limit(limit)
    ).all()
    return services


@router.get("/{service_id}", response_model=ServiceRead)
def get_service(
    service_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    service = session.get(Service, service_id)
    if not service or service.is_deleted:
        raise HTTPException(status_code=404, detail="Service not found")
    return service


@router.post("/", response_model=ServiceRead)
def create_service(
    service: ServiceCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_role(["admin", "maintainer"])),
):
    db_service = Service.model_validate(service)
    session.add(db_service)
    session.commit()
    session.refresh(db_service)
    return db_service


@router.put("/{service_id}", response_model=ServiceRead)
def update_service(
    service_id: int,
    service_update: ServiceCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_role(["admin", "maintainer"])),
):
    service = session.get(Service, service_id)
    if not service or service.is_deleted:
        raise HTTPException(status_code=404, detail="Service not found")

    update_data = service_update.model_dump()
    for key, value in update_data.items():
        setattr(service, key, value)
    service.updated_at = datetime.now(timezone.utc)

    session.add(service)
    session.commit()
    session.refresh(service)
    return service


@router.delete("/{service_id}")
def delete_service(
    service_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_role(["admin"])),
):
    """M4: Soft-delete — sets is_deleted=True."""
    service = session.get(Service, service_id)
    if not service or service.is_deleted:
        raise HTTPException(status_code=404, detail="Service not found")

    service.is_deleted = True
    service.updated_at = datetime.now(timezone.utc)
    session.add(service)
    session.commit()
    return {"message": "Service deleted", "id": service_id}


@router.post("/{service_id}/test-connection", response_model=TestConnectionResult)
def test_connection(
    service_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_role(["admin", "maintainer"])),
):
    service = session.get(Service, service_id)
    if not service or service.is_deleted:
        raise HTTPException(status_code=404, detail="Service not found")

    result = llm_client.test_connection(service.endpoint_url, service.model_name)
    service.status = "active" if result["success"] else "error"
    service.updated_at = datetime.now(timezone.utc)
    session.add(service)
    session.commit()

    return TestConnectionResult(**result)
