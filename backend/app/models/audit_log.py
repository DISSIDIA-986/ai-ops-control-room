from datetime import datetime, timezone

from sqlmodel import SQLModel, Field


class AuditLog(SQLModel, table=True):
    __tablename__ = "audit_log"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int | None = Field(default=None, foreign_key="users.id")
    username: str = Field(max_length=100)
    action: str = Field(max_length=50)  # create | update | delete | approve | login
    target_table: str = Field(max_length=50)
    target_id: int | None = None
    details: str | None = None  # JSON string
    ip_address: str | None = Field(default=None, max_length=50)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AuditLogRead(SQLModel):
    id: int
    user_id: int | None
    username: str
    action: str
    target_table: str
    target_id: int | None
    details: str | None
    ip_address: str | None
    timestamp: datetime
