from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Timestamped


class RobotCreate(BaseModel):
    warehouse_id: UUID
    code: str = Field(min_length=1, max_length=64)
    kind: str = Field(pattern="^(amr|agv|arm|drone)$")
    payload_capacity_kg: int = Field(default=20, ge=0)


class RobotUpdate(BaseModel):
    status: str | None = None
    battery_pct: int | None = Field(default=None, ge=0, le=100)
    current_bin_id: UUID | None = None
    payload_capacity_kg: int | None = Field(default=None, ge=0)


class RobotRead(Timestamped):
    warehouse_id: UUID
    code: str
    kind: str
    status: str
    battery_pct: int
    payload_capacity_kg: int
    current_bin_id: UUID | None
    last_seen_at: datetime | None


class RobotTelemetry(BaseModel):
    battery_pct: int | None = Field(default=None, ge=0, le=100)
    status: str | None = None
    current_bin_id: UUID | None = None


class RobotTaskCreate(BaseModel):
    warehouse_id: UUID
    kind: str = Field(pattern="^(move|pick|putaway|charge)$")
    source_bin_id: UUID | None = None
    destination_bin_id: UUID | None = None
    sku_id: UUID | None = None
    quantity: int = Field(default=0, ge=0)
    priority: int = 0
    required_kind: str | None = Field(default=None, pattern="^(amr|agv|arm|drone)$")


class RobotTaskAck(BaseModel):
    success: bool = True
    error: str | None = None


class RobotTaskRead(Timestamped):
    warehouse_id: UUID
    kind: str
    source_bin_id: UUID | None
    destination_bin_id: UUID | None
    sku_id: UUID | None
    quantity: int
    priority: int
    required_kind: str | None
    assigned_robot_id: UUID | None
    status: str
    error: str | None
    dispatched_at: datetime | None
    completed_at: datetime | None


class FleetSnapshot(BaseModel):
    warehouse_id: UUID | None
    robots: list[RobotRead]
    by_status: dict[str, int]
    avg_battery_pct: float
    queued_tasks: int
    in_flight_tasks: int
    completed_today: int
