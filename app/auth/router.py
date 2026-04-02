import uuid

from fastapi import APIRouter, Depends, status

from app.auth import service
from app.auth.schemas import (
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    RoleAssignRequest,
    UserDTO,
)
from app.dependencies import CurrentUser, DbSession, require_role

router = APIRouter()


# ── Public auth endpoints ────────────────────────────────────────────

@router.post("/auth/register", response_model=UserDTO, status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, db: DbSession):
    return service.register(db, req)


@router.post("/auth/login", response_model=LoginResponse)
def login(req: LoginRequest, db: DbSession):
    return service.login(db, req.username, req.password)


@router.get("/auth/me", response_model=UserDTO)
def me(db: DbSession, user: CurrentUser):
    return service.get_user_by_id(db, user["user_id"])


# ── Admin endpoints ──────────────────────────────────────────────────

@router.get("/admin/users", response_model=list[UserDTO])
def list_users(db: DbSession, _user: dict = Depends(require_role("ADMIN"))):
    return service.list_users(db)


@router.put("/admin/users/{user_id}/roles", response_model=UserDTO)
def change_roles(
    user_id: uuid.UUID,
    body: RoleAssignRequest,
    db: DbSession,
    _user: dict = Depends(require_role("ADMIN")),
):
    return service.change_roles(db, user_id, body.roles)


@router.delete("/admin/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_user(
    user_id: uuid.UUID,
    db: DbSession,
    _user: dict = Depends(require_role("ADMIN")),
):
    service.deactivate_user(db, user_id)
