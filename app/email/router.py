import uuid

from fastapi import APIRouter, status

from app.dependencies import CurrentUser, DbSession
from app.email import service
from app.email.schemas import (
    EmailEnqueueRequest,
    EmailTaskDTO,
    FetchIncomingRequest,
    FetchIncomingResponse,
    IncomingEmailDTO,
)

router = APIRouter()


# ── Public ───────────────────────────────────────────────────────────

@router.get("/email/tasks", response_model=list[EmailTaskDTO])
def list_tasks(db: DbSession, _user: CurrentUser):
    return service.list_tasks(db)


@router.get("/email/tasks/{task_id}", response_model=EmailTaskDTO)
def get_task(task_id: uuid.UUID, db: DbSession, _user: CurrentUser):
    return service.get_task(db, task_id)


@router.get("/email/incoming", response_model=list[IncomingEmailDTO])
def list_incoming(db: DbSession, _user: CurrentUser):
    return service.list_incoming(db)


# ── Internal (called by sync / document modules directly) ────────────

@router.post("/internal/email/enqueue", response_model=EmailTaskDTO, status_code=status.HTTP_202_ACCEPTED, include_in_schema=False)
def enqueue(body: EmailEnqueueRequest, db: DbSession):
    return service.enqueue_email(
        db=db,
        document_id=body.document_id,
        recipient_email=body.recipient_email,
        sender_email=body.sender_email,
        subject=body.subject,
        attachment_data=body.attachment_data,
        attachment_filename=body.attachment_filename,
    )


@router.post("/internal/email/fetch-incoming", response_model=FetchIncomingResponse, include_in_schema=False)
def fetch_incoming(body: FetchIncomingRequest, db: DbSession):
    return service.fetch_incoming(db, body.folder)
