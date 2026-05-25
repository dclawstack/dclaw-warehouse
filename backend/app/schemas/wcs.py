from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Timestamped


class WCSDeviceCreate(BaseModel):
    warehouse_id: UUID
    code: str = Field(min_length=1, max_length=64)
    kind: str
    address: str | None = None
    lanes_count: int = Field(default=1, ge=1)


class WCSDeviceUpdate(BaseModel):
    status: str | None = None
    address: str | None = None
    lanes_count: int | None = Field(default=None, ge=1)


class WCSDeviceRead(Timestamped):
    warehouse_id: UUID
    code: str
    kind: str
    status: str
    address: str | None
    lanes_count: int


class WCSCommandCreate(BaseModel):
    device_id: UUID
    kind: str = Field(min_length=1, max_length=64)
    payload: dict[str, Any] = Field(default_factory=dict)


class WCSCommandRead(Timestamped):
    device_id: UUID
    kind: str
    payload: dict[str, Any]
    status: str
    dispatched_at: datetime | None
    acknowledged_at: datetime | None
    error: str | None


class WCSCommandAck(BaseModel):
    success: bool = True
    error: str | None = None


class WCSEventCreate(BaseModel):
    device_id: UUID
    kind: str = Field(min_length=1, max_length=64)
    payload: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime | None = None


class WCSEventRead(Timestamped):
    device_id: UUID
    kind: str
    payload: dict[str, Any]
    occurred_at: datetime


class SortationRuleCreate(BaseModel):
    device_id: UUID
    lane: int = Field(ge=1)
    priority: int = 0
    sku_id: UUID | None = None
    sku_code_pattern: str | None = Field(default=None, max_length=64)


class SortationRuleRead(Timestamped):
    device_id: UUID
    sku_id: UUID | None
    sku_code_pattern: str | None
    lane: int
    priority: int


class SortQuery(BaseModel):
    device_id: UUID
    sku_id: UUID


class SortResult(BaseModel):
    device_id: UUID
    sku_id: UUID
    lane: int | None
