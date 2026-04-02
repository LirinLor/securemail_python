from collections import defaultdict
from datetime import datetime

from sqlalchemy.orm import Session

from app.document.models import AuditLog
from app.email.models import EmailTask
from app.sync.schemas import (
    EmailReportDTO,
    OperationsReportDTO,
    OperationTypeStats,
    SummaryReportDTO,
)


def _parse_date(date_str: str) -> datetime:
    return datetime.fromisoformat(date_str)


def email_report(db: Session, from_date: str, to_date: str) -> EmailReportDTO:
    from_dt = _parse_date(from_date)
    to_dt = _parse_date(to_date)
    tasks = db.query(EmailTask).filter(EmailTask.created_at.between(from_dt, to_dt)).all()

    total = len(tasks)
    sent = sum(1 for t in tasks if t.status == "SENT")
    failed = sum(1 for t in tasks if t.status == "FAILED")

    days = max((to_dt - from_dt).days, 1)
    avg_per_day = round(total / days, 2)
    failure_rate = round(failed / total, 4) if total > 0 else 0.0

    return EmailReportDTO(total=total, sent=sent, failed=failed, avg_per_day=avg_per_day, failure_rate=failure_rate)


def operations_report(db: Session, from_date: str, to_date: str) -> OperationsReportDTO:
    from_dt = _parse_date(from_date)
    to_dt = _parse_date(to_date)
    logs = db.query(AuditLog).filter(AuditLog.created_at.between(from_dt, to_dt)).all()

    by_op: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "successful": 0})
    for log in logs:
        by_op[log.operation]["total"] += 1
        if log.status == "SUCCESS":
            by_op[log.operation]["successful"] += 1

    stats = []
    total_all = sum(v["total"] for v in by_op.values())
    success_all = sum(v["successful"] for v in by_op.values())
    for op, counts in by_op.items():
        rate = round(counts["successful"] / counts["total"], 4) if counts["total"] > 0 else 0.0
        stats.append(OperationTypeStats(operation=op, total=counts["total"], successful=counts["successful"], success_rate=rate))

    overall = round(success_all / total_all, 4) if total_all > 0 else 0.0
    return OperationsReportDTO(by_type=stats, overall_success_rate=overall)


def summary_report(db: Session, from_date: str, to_date: str) -> SummaryReportDTO:
    return SummaryReportDTO(
        period_from=from_date,
        period_to=to_date,
        emails=email_report(db, from_date, to_date),
        operations=operations_report(db, from_date, to_date),
    )
