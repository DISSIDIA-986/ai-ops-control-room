from fastapi import Depends, HTTPException, status

from backend.app.deps.auth import get_current_user
from backend.app.models.user import User


def require_role(allowed_roles: list[str]):
    """FastAPI dependency that checks user role."""

    def role_checker(current_user: User = Depends(get_current_user)):
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' not authorized. Required: {allowed_roles}",
            )

    return role_checker
