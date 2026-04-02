import uuid
from datetime import datetime

from pydantic import BaseModel


class DocumentDTO(BaseModel):
    id: uuid.UUID
    owner_id: uuid.UUID | None = None
    filename: str
    status: str
    signature: str | None = None
    sender_id: uuid.UUID | None = None
    recipient_id: uuid.UUID | None = None
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class SignatureResultDTO(BaseModel):
    document_id: uuid.UUID
    signature: str
    status: str


class VerificationResultDTO(BaseModel):
    document_id: uuid.UUID
    valid: bool
    status: str


class PublicKeyDTO(BaseModel):
    user_id: uuid.UUID
    public_key_pem: str
    algorithm: str
    key_size: int


class AuditRecordDTO(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    document_id: uuid.UUID
    operation: str
    status: str
    details: str | None = None
    created_at: datetime | None = None

    model_config = {"from_attributes": True}
