import uuid
from datetime import datetime

from pydantic import BaseModel


class EmailTaskDTO(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    sender_email: str
    recipient_email: str
    subject: str
    status: str
    attempts: int
    last_error: str | None = None
    created_at: datetime | None = None
    sent_at: datetime | None = None

    model_config = {"from_attributes": True}


class EmailEnqueueRequest(BaseModel):
    document_id: uuid.UUID
    recipient_email: str
    sender_email: str
    subject: str
    attachment_data: str | None = None
    attachment_filename: str | None = None


class IncomingEmailDTO(BaseModel):
    id: uuid.UUID
    message_id: str
    from_address: str
    subject: str | None = None
    has_attachment: bool
    processed: bool
    received_at: datetime | None = None

    model_config = {"from_attributes": True}


class FetchIncomingRequest(BaseModel):
    folder: str = "INBOX"


class FetchIncomingResponse(BaseModel):
    found: int
    new_count: int
    duplicates: int
