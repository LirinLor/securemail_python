import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=100)


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    token: str
    type: str = "Bearer"
    expires_in: int


class UserDTO(BaseModel):
    id: uuid.UUID
    username: str
    email: str
    roles: list[str]
    active: bool
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class RoleAssignRequest(BaseModel):
    roles: list[str]
