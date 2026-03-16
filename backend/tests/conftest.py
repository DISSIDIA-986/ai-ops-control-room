"""Shared test fixtures — in-memory SQLite, authenticated test client."""

import jwt
import pytest
import bcrypt
from datetime import datetime, timedelta, timezone

from sqlmodel import SQLModel, Session, create_engine
from sqlmodel.pool import StaticPool
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.database import get_session
from backend.app.config import settings
from backend.app.models.user import User
from backend.app.models.service import Service


@pytest.fixture(name="engine")
def engine_fixture():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    return engine


@pytest.fixture(name="session")
def session_fixture(engine):
    with Session(engine) as session:
        yield session


@pytest.fixture(name="seed_users")
def seed_users_fixture(session):
    """Create test users: admin, maintainer, viewer."""
    users = {}
    for username, role in [("admin", "admin"), ("maintainer1", "maintainer"), ("viewer1", "viewer")]:
        user = User(
            username=username,
            password_hash=bcrypt.hashpw(f"{username}pass".encode(), bcrypt.gensalt()).decode(),
            role=role,
        )
        session.add(user)
    session.commit()

    for username in ["admin", "maintainer1", "viewer1"]:
        from sqlmodel import select
        user = session.exec(select(User).where(User.username == username)).one()
        users[username] = user
    return users


@pytest.fixture(name="seed_service")
def seed_service_fixture(session):
    """Create a test service."""
    service = Service(
        name="test-chatbot",
        owner="Test Team",
        environment="dev",
        model_name="qwen3.5:4b",
        sensitivity="internal",
        endpoint_url="http://localhost:11434/v1",
        status="active",
    )
    session.add(service)
    session.commit()
    session.refresh(service)
    return service


def make_token(user: User) -> str:
    """Generate a JWT token for a test user."""
    expire = datetime.now(timezone.utc) + timedelta(hours=1)
    payload = {"sub": str(user.id), "role": user.role, "exp": expire}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


@pytest.fixture(name="client")
def client_fixture(session):
    """TestClient with session override."""
    def get_session_override():
        yield session

    app.dependency_overrides[get_session] = get_session_override
    client = TestClient(app, raise_server_exceptions=False)
    yield client
    app.dependency_overrides.clear()


@pytest.fixture(name="admin_headers")
def admin_headers_fixture(seed_users):
    token = make_token(seed_users["admin"])
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(name="maintainer_headers")
def maintainer_headers_fixture(seed_users):
    token = make_token(seed_users["maintainer1"])
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(name="viewer_headers")
def viewer_headers_fixture(seed_users):
    token = make_token(seed_users["viewer1"])
    return {"Authorization": f"Bearer {token}"}
