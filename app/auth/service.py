import uuid

from sqlalchemy.orm import Session

from app.auth.models import Role, User
from app.auth.schemas import LoginResponse, RegisterRequest, UserDTO
from app.config import settings
from app.exceptions import ConflictError, NotFoundError, UnauthorizedError
from app.security import create_jwt, hash_password, verify_password


def _user_to_dto(user: User) -> UserDTO:
    return UserDTO(
        id=user.id,
        username=user.username,
        email=user.email,
        roles=[r.name for r in user.roles],
        active=user.is_active,
        created_at=user.created_at,
    )


def register(db: Session, req: RegisterRequest) -> UserDTO:
    if db.query(User).filter(User.username == req.username).first():
        raise ConflictError(f"Username '{req.username}' already exists")
    if db.query(User).filter(User.email == req.email).first():
        raise ConflictError(f"Email '{req.email}' already registered")

    user_role = db.query(Role).filter(Role.name == "USER").first()
    if not user_role:
        raise RuntimeError("Default role USER not found. Run migrations first.")

    user = User(
        username=req.username,
        email=req.email,
        password_hash=hash_password(req.password),
        roles=[user_role],
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _user_to_dto(user)


def login(db: Session, username: str, password: str) -> LoginResponse:
    user = db.query(User).filter(User.username == username).first()
    if not user or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid credentials")
    if not user.is_active:
        raise UnauthorizedError("Account deactivated")

    roles = [r.name for r in user.roles]
    token = create_jwt(user.id, user.username, roles)
    return LoginResponse(
        token=token,
        expires_in=settings.jwt_expiration_seconds,
    )


def get_user_by_id(db: Session, user_id: uuid.UUID) -> UserDTO:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise NotFoundError(f"User {user_id} not found")
    return _user_to_dto(user)


def list_users(db: Session) -> list[UserDTO]:
    users = db.query(User).all()
    return [_user_to_dto(u) for u in users]


def change_roles(db: Session, user_id: uuid.UUID, role_names: list[str]) -> UserDTO:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise NotFoundError(f"User {user_id} not found")

    roles = []
    for name in role_names:
        role = db.query(Role).filter(Role.name == name).first()
        if not role:
            raise NotFoundError(f"Role '{name}' not found")
        roles.append(role)

    user.roles = roles
    db.commit()
    db.refresh(user)
    return _user_to_dto(user)


def deactivate_user(db: Session, user_id: uuid.UUID) -> None:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise NotFoundError(f"User {user_id} not found")
    user.is_active = False
    db.commit()
