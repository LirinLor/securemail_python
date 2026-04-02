import logging
import threading
from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from app.email.service import fetch_incoming
from app.exceptions import ConflictError
from app.sync.models import SyncLog
from app.sync.schemas import SyncResultDTO

logger = logging.getLogger(__name__)

_sync_lock = threading.Lock()


def trigger_sync(
    db: Session,
    sync_type: str = "MANUAL",
    period_from: date | None = None,
    period_to: date | None = None,
) -> SyncResultDTO:
    if not _sync_lock.acquire(blocking=False):
        raise ConflictError("Sync already in progress")

    started = datetime.now(timezone.utc)
    log = SyncLog(sync_type=sync_type, status="RUNNING", period_from=period_from, period_to=period_to)
    db.add(log)
    db.commit()
    db.refresh(log)

    try:
        result = fetch_incoming(db, folder="INBOX")
        log.status = "SUCCESS"
        log.found_count = result.found
        log.new_count = result.new_count
    except Exception as e:
        log.status = "FAILED"
        log.error_message = str(e)
        logger.error("Sync failed: %s", e)
    finally:
        log.finished_at = datetime.now(timezone.utc)
        db.commit()
        _sync_lock.release()

    duration_ms = int((log.finished_at - started).total_seconds() * 1000)
    return SyncResultDTO(
        sync_id=log.id,
        sync_type=log.sync_type,
        status=log.status,
        found=log.found_count or 0,
        new_count=log.new_count or 0,
        duration_ms=duration_ms,
    )


def get_history(db: Session, page: int = 0, size: int = 20) -> list[SyncLog]:
    return (
        db.query(SyncLog)
        .order_by(SyncLog.started_at.desc())
        .offset(page * size)
        .limit(size)
        .all()
    )
