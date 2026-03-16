from datetime import datetime, timezone

from sqlmodel import SQLModel, Field


class UserBase(SQLModel):
    username: str = Field(max_length=100, unique=True)
    role: str = Field(max_length=20, default="viewer")  # admin | maintainer | viewer


class User(UserBase, table=True):
    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    password_hash: str = Field(max_length=255)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class UserCreate(SQLModel):
    username: str
    password: str
    role: str = "viewer"


class UserRead(SQLModel):
    id: int
    username: str
    role: str
    created_at: datetime
