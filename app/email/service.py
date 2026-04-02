import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.email import imap_client, smtp_client
from app.email.models import EmailTask, IncomingEmail
from app.email.schemas import (
    EmailTaskDTO,
    FetchIncomingResponse,
    IncomingEmailDTO,
)
from app.exceptions import ConflictError, NotFoundError

logger = logging.getLogger(__name__)

BASE_DELAY_MS = 30_000
MAX_RETRIES = 3


def _task_to_dto(task: EmailTask) -> EmailTaskDTO:
    return EmailTaskDTO.model_validate(task)


# ── Enqueue ──────────────────────────────────────────────────────────

def enqueue_email(
    db: Session,
    document_id: uuid.UUID,
    recipient_email: str,
    sender_email: str,
    subject: str,
    attachment_data: str | None = None,
    attachment_filename: str | None = None,
) -> EmailTaskDTO:
    active = (
        db.query(EmailTask)
        .filter(
            EmailTask.document_id == document_id,
            EmailTask.status.in_(["PENDING", "SENDING", "RETRY"]),
        )
        .first()
    )
    if active:
        raise ConflictError("Active email task already exists for this document")

    task = EmailTask(
        document_id=document_id,
        sender_email=sender_email,
        recipient_email=recipient_email,
        subject=subject,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return _task_to_dto(task)


# ── Outbox Processing ────────────────────────────────────────────────

def process_outbox(db: Session) -> int:
    """Poll and send pending/retry email tasks. Returns count of processed tasks."""
    now = datetime.now(timezone.utc)
    tasks = (
        db.query(EmailTask)
        .filter(EmailTask.status.in_(["PENDING", "RETRY"]))
        .filter((EmailTask.next_retry_at.is_(None)) | (EmailTask.next_retry_at <= now))
        .all()
    )
    processed = 0
    for task in tasks:
        task.status = "SENDING"
        db.commit()
        try:
            smtp_client.send_email(task.recipient_email, task.subject)
            task.status = "SENT"
            task.sent_at = now
        except Exception as e:
            task.attempts += 1
            task.last_error = str(e)
            if task.attempts >= task.max_retries:
                task.status = "FAILED"
            else:
                task.status = "RETRY"
                delay_ms = BASE_DELAY_MS * (2 ** (task.attempts - 1))
                task.next_retry_at = now + timedelta(milliseconds=delay_ms)
            logger.warning("Email send failed for task %s: %s", task.id, e)
        db.commit()
        processed += 1
    return processed


# ── Fetch Incoming ───────────────────────────────────────────────────

def fetch_incoming(db: Session, folder: str = "INBOX") -> FetchIncomingResponse:
    fetched = imap_client.fetch_unseen(folder)
    new_count = 0
    duplicates = 0
    for email_msg in fetched:
        exists = db.query(IncomingEmail).filter(IncomingEmail.message_id == email_msg.message_id).first()
        if exists:
            duplicates += 1
            continue
        db.add(IncomingEmail(
            message_id=email_msg.message_id,
            from_address=email_msg.from_address,
            subject=email_msg.subject,
            has_attachment=email_msg.has_attachment,
        ))
        new_count += 1
    db.commit()
    return FetchIncomingResponse(found=len(fetched), new_count=new_count, duplicates=duplicates)


# ── List / Get ───────────────────────────────────────────────────────

def list_tasks(db: Session) -> list[EmailTaskDTO]:
    return [_task_to_dto(t) for t in db.query(EmailTask).order_by(EmailTask.created_at.desc()).all()]


def get_task(db: Session, task_id: uuid.UUID) -> EmailTaskDTO:
    task = db.query(EmailTask).filter(EmailTask.id == task_id).first()
    if not task:
        raise NotFoundError(f"Email task {task_id} not found")
    return _task_to_dto(task)


def list_incoming(db: Session) -> list[IncomingEmailDTO]:
    emails = db.query(IncomingEmail).order_by(IncomingEmail.received_at.desc()).all()
    return [IncomingEmailDTO.model_validate(e) for e in emails]
