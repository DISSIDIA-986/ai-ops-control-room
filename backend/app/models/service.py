from datetime import datetime, timezone

from sqlmodel import SQLModel, Field


class ServiceBase(SQLModel):
    name: str = Field(max_length=200)
    owner: str = Field(max_length=100)
    environment: str = Field(max_length=20)  # dev | prod
    model_name: str = Field(max_length=100)
    sensitivity: str = Field(max_length=20)  # public | internal | confidential
    endpoint_url: str = Field(max_length=500)


class Service(ServiceBase, table=True):
    __tablename__ = "services"

    id: int | None = Field(default=None, primary_key=True)
    status: str = Field(default="active", max_length=20)
    is_deleted: bool = Field(default=False)  # M4: soft-delete
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ServiceCreate(ServiceBase):
    pass


class ServiceRead(ServiceBase):
    id: int
    status: str
    created_at: datetime
    updated_at: datetime


class TestConnectionResult(SQLModel):
    success: bool
    latency_ms: float | None = None
    error: str | None = None
