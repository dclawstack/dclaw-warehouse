from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Timestamped


class WorkerCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    role: str = Field(default="picker", max_length=32)
    hire_date: datetime | None = None
    hourly_rate_cents: int | None = Field(default=None, ge=0)


class WorkerUpdate(BaseModel):
    name: str | None = None
    role: str | None = None
    hire_date: datetime | None = None
    hourly_rate_cents: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class WorkerRead(Timestamped):
    code: str
    name: str
    role: str
    hire_date: datetime | None
    hourly_rate_cents: int | None
    is_active: bool


class ShiftCreate(BaseModel):
    worker_id: UUID
    warehouse_id: UUID
    role: str = Field(default="picker", max_length=32)
    scheduled_start: datetime
    scheduled_end: datetime
    notes: str | None = None


class ShiftRead(Timestamped):
    worker_id: UUID
    warehouse_id: UUID
    role: str
    scheduled_start: datetime
    scheduled_end: datetime
    actual_start: datetime | None
    actual_end: datetime | None
    status: str
    notes: str | None


class ClockEvent(BaseModel):
    at: datetime | None = None  # default to server "now"


class WorkerProductivityRead(BaseModel):
    worker_id: UUID
    code: str
    name: str
    role: str
    picks_completed: int
    units_picked: int
    putaway_completed: int
    units_put_away: int
    shift_hours: float
    units_per_hour: float


class ForecastRead(BaseModel):
    lookback_days: int
    days_with_data: int
    avg_daily_units: float
    forecast_next_day_units: float
    target_picks_per_worker_per_day: int
    required_workers: int
    scheduled_workers_today: int
    capacity_gap: int
