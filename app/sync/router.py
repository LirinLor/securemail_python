from fastapi import APIRouter, Depends, Query

from app.dependencies import CurrentUser, DbSession, require_role
from app.sync import reports, service
from app.sync.schemas import (
    EmailReportDTO,
    OperationsReportDTO,
    PeriodSyncRequest,
    SummaryReportDTO,
    SyncHistoryDTO,
    SyncResultDTO,
)

router = APIRouter()


# ── Sync endpoints ───────────────────────────────────────────────────

@router.post("/sync/trigger", response_model=SyncResultDTO)
def trigger_sync(db: DbSession, _user: CurrentUser):
    return service.trigger_sync(db, sync_type="MANUAL")


@router.post("/sync/period", response_model=SyncResultDTO)
def period_sync(body: PeriodSyncRequest, db: DbSession, _user: CurrentUser):
    return service.trigger_sync(db, sync_type="PERIOD", period_from=body.start_date, period_to=body.end_date)


@router.get("/sync/history", response_model=list[SyncHistoryDTO])
def sync_history(db: DbSession, _user: CurrentUser, page: int = 0, size: int = 20):
    logs = service.get_history(db, page, size)
    return [SyncHistoryDTO.model_validate(l) for l in logs]


# ── Report endpoints ─────────────────────────────────────────────────

@router.get("/reports/emails", response_model=EmailReportDTO)
def email_report(
    db: DbSession,
    _user: dict = Depends(require_role("ADMIN", "AUDITOR")),
    from_date: str = Query(..., alias="from"),
    to_date: str = Query(..., alias="to"),
):
    return reports.email_report(db, from_date, to_date)


@router.get("/reports/operations", response_model=OperationsReportDTO)
def operations_report(
    db: DbSession,
    _user: dict = Depends(require_role("ADMIN", "AUDITOR")),
    from_date: str = Query(..., alias="from"),
    to_date: str = Query(..., alias="to"),
):
    return reports.operations_report(db, from_date, to_date)


@router.get("/reports/summary", response_model=SummaryReportDTO)
def summary_report(
    db: DbSession,
    _user: dict = Depends(require_role("ADMIN", "AUDITOR")),
    from_date: str = Query(..., alias="from"),
    to_date: str = Query(..., alias="to"),
):
    return reports.summary_report(db, from_date, to_date)
