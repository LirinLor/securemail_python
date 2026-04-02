import uuid
from datetime import date, datetime

from pydantic import BaseModel


class SyncResultDTO(BaseModel):
    sync_id: uuid.UUID
    sync_type: str
    status: str
    found: int
    new_count: int
    duration_ms: int


class SyncHistoryDTO(BaseModel):
    id: uuid.UUID
    sync_type: str
    status: str
    found: int | None = None
    new_count: int | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    period_from: date | None = None
    period_to: date | None = None

    model_config = {"from_attributes": True}


class PeriodSyncRequest(BaseModel):
    start_date: date
    end_date: date


class EmailReportDTO(BaseModel):
    total: int
    sent: int
    failed: int
    avg_per_day: float
    failure_rate: float


class OperationTypeStats(BaseModel):
    operation: str
    total: int
    successful: int
    success_rate: float


class OperationsReportDTO(BaseModel):
    by_type: list[OperationTypeStats]
    overall_success_rate: float


class SummaryReportDTO(BaseModel):
    period_from: str
    period_to: str
    emails: EmailReportDTO
    operations: OperationsReportDTO
