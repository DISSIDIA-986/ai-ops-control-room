from datetime import datetime, timezone

from sqlmodel import SQLModel, Field


class IncidentBase(SQLModel):
    service_id: int = Field(foreign_key="services.id")
    severity: str = Field(max_length=20)  # critical | high | medium | low
    title: str = Field(max_length=300)
    symptoms: str
    timeline: str | None = Field(default=None, max_length=2000)


class Incident(IncidentBase, table=True):
    __tablename__ = "incidents"

    id: int | None = Field(default=None, primary_key=True)
    created_by: int = Field(foreign_key="users.id")
    checklist_json: str | None = None
    llm_summary: str | None = None
    llm_root_cause: str | None = None
    human_approved: bool = Field(default=False)
    approved_by: int | None = Field(default=None, foreign_key="users.id")
    maintenance_plan_json: str | None = None
    status: str = Field(default="open", max_length=20)  # open | investigating | resolved | closed
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class IncidentCreate(SQLModel):
    service_id: int
    severity: str
    title: str
    symptoms: str
    timeline: str | None = Field(default=None, max_length=2000)


class IncidentRead(SQLModel):
    id: int
    service_id: int
    created_by: int
    severity: str
    title: str
    symptoms: str
    timeline: str | None
    checklist_json: str | None
    llm_summary: str | None
    llm_root_cause: str | None
    human_approved: bool
    approved_by: int | None
    maintenance_plan_json: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class ApproveSummaryRequest(SQLModel):
    summary: str
    root_causes: str
