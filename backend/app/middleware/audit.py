"""Custom audit middleware (C2: replaces fastapi-audit-log dependency)."""

from datetime import datetime, timezone

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from sqlmodel import Session

from backend.app.database import engine
from backend.app.models.audit_log import AuditLog

AUDITED_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
EXCLUDED_PATHS = {"/api/auth/login", "/docs", "/openapi.json", "/redoc"}


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)

        if request.method not in AUDITED_METHODS:
            return response
        if any(request.url.path.startswith(p) for p in EXCLUDED_PATHS):
            return response
        if response.status_code >= 400:
            return response

        user_id = getattr(request.state, "user_id", None)
        username = getattr(request.state, "username", "anonymous")

        try:
            entry = AuditLog(
                user_id=user_id,
                username=username,
                action=request.method.lower(),
                target_table=request.url.path,
                target_id=None,
                details=None,
                ip_address=request.client.host if request.client else None,
                timestamp=datetime.now(timezone.utc),
            )
            with Session(engine) as session:
                session.add(entry)
                session.commit()
        except Exception:
            pass  # Don't let audit failures break requests

        return response
