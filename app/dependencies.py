import uuid
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import ForbiddenError, UnauthorizedError
from app.security import decode_jwt

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(authorization: str = Header(default=None)) -> dict:
    """Extract and validate JWT from Authorization header."""
    if not authorization or not authorization.startswith("Bearer "):
        raise UnauthorizedError("Missing or invalid Authorization header")
    token = authorization.removeprefix("Bearer ")
    try:
        payload = decode_jwt(token)
    except Exception:
        raise UnauthorizedError("Invalid or expired token")
    return {
        "user_id": uuid.UUID(payload["sub"]),
        "username": payload["username"],
        "roles": payload.get("roles", []),
    }


CurrentUser = Annotated[dict, Depends(get_current_user)]


def require_role(*allowed_roles: str):
    """Dependency factory: ensures user has at least one of the allowed roles."""
    def checker(user: CurrentUser) -> dict:
        if not any(r in user["roles"] for r in allowed_roles):
            raise ForbiddenError("Insufficient permissions")
        return user
    return checker
