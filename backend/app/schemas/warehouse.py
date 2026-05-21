from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Timestamped


class WarehouseCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=255)
    address: str | None = Field(default=None, max_length=500)


class WarehouseUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=500)


class WarehouseRead(Timestamped):
    code: str
    name: str
    address: str | None


class ZoneCreate(BaseModel):
    warehouse_id: UUID
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=255)
    kind: str = Field(default="storage", max_length=32)


class ZoneUpdate(BaseModel):
    name: str | None = None
    kind: str | None = None


class ZoneRead(Timestamped):
    warehouse_id: UUID
    code: str
    name: str
    kind: str


class BinCreate(BaseModel):
    zone_id: UUID
    code: str = Field(min_length=1, max_length=64)
    aisle: str | None = None
    rack: str | None = None
    shelf: str | None = None
    position: str | None = None
    capacity_units: int = Field(default=0, ge=0)


class BinUpdate(BaseModel):
    aisle: str | None = None
    rack: str | None = None
    shelf: str | None = None
    position: str | None = None
    capacity_units: int | None = None


class BinRead(Timestamped):
    zone_id: UUID
    code: str
    aisle: str | None
    rack: str | None
    shelf: str | None
    position: str | None
    capacity_units: int
