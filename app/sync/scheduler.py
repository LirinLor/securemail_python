"""Background scheduler for periodic IMAP sync and outbox processing."""

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.config import settings
from app.database import SessionLocal

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def _run_scheduled_sync():
    """Triggered by APScheduler: fetch incoming emails."""
    from app.sync.service import trigger_sync

    db = SessionLocal()
    try:
        result = trigger_sync(db, sync_type="SCHEDULED")
        logger.info("Scheduled sync: found=%d, new=%d", result.found, result.new_count)
    except Exception as e:
        logger.warning("Scheduled sync skipped or failed: %s", e)
    finally:
        db.close()


def _run_outbox_processor():
    """Triggered by APScheduler: process pending email tasks."""
    from app.email.service import process_outbox

    db = SessionLocal()
    try:
        count = process_outbox(db)
        if count:
            logger.info("Outbox: processed %d tasks", count)
    except Exception as e:
        logger.error("Outbox processing failed: %s", e)
    finally:
        db.close()


def start_scheduler():
    global _scheduler
    if _scheduler is not None:
        return
    _scheduler = BackgroundScheduler()
    _scheduler.add_job(_run_scheduled_sync, "interval", seconds=settings.sync_interval_seconds, id="imap_sync")
    _scheduler.add_job(_run_outbox_processor, "interval", seconds=10, id="outbox_processor")
    _scheduler.start()
    logger.info("Scheduler started (sync every %ds, outbox every 10s)", settings.sync_interval_seconds)


def stop_scheduler():
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
