from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Timestamped


class DockDoorCreate(BaseModel):
    warehouse_id: UUID
    number: str = Field(min_length=1, max_length=16)
    kind: str = Field(default="any", max_length=16)


class DockDoorUpdate(BaseModel):
    kind: str | None = None
    status: str | None = None


class DockDoorRead(Timestamped):
    warehouse_id: UUID
    number: str
    kind: str
    status: str


class TrailerCreate(BaseModel):
    license_plate: str = Field(min_length=1, max_length=32)
    carrier: str | None = Field(default=None, max_length=128)
    kind: str = Field(default="dry", max_length=16)


class TrailerRead(Timestamped):
    license_plate: str
    carrier: str | None
    kind: str


class AppointmentCreate(BaseModel):
    trailer_id: UUID
    warehouse_id: UUID
    kind: str = Field(pattern="^(inbound|outbound)$")
    scheduled_at: datetime
    asn_id: UUID | None = None
    order_id: UUID | None = None
    priority: int = 0
    notes: str | None = None


class AppointmentUpdate(BaseModel):
    scheduled_at: datetime | None = None
    priority: int | None = None
    notes: str | None = None


class AppointmentRead(Timestamped):
    trailer_id: UUID
    warehouse_id: UUID
    dock_door_id: UUID | None
    kind: str
    asn_id: UUID | None
    order_id: UUID | None
    scheduled_at: datetime
    priority: int
    status: str
    checked_in_at: datetime | None
    docked_at: datetime | None
    departed_at: datetime | None
    notes: str | None


class AssignDockRequest(BaseModel):
    dock_door_id: UUID | None = None
    """Optional — when omitted, the service auto-picks a matching free dock."""


class YardSnapshot(BaseModel):
    warehouse_id: UUID | None
    dock_doors: list[DockDoorRead]
    docks_available: int
    docks_occupied: int
    trailers_in_yard: int
    upcoming_today: int
    appointments_today: list[AppointmentRead]