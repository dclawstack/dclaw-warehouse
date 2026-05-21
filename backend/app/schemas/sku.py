from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Timestamped


class SKUCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    unit_of_measure: str = Field(default="EA", max_length=16)
    length_cm: int | None = Field(default=None, ge=0)
    width_cm: int | None = Field(default=None, ge=0)
    height_cm: int | None = Field(default=None, ge=0)
    weight_g: int | None = Field(default=None, ge=0)
    velocity_class: str | None = Field(default=None, pattern="^[ABC]$")


class SKUUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    unit_of_measure: str | None = None
    length_cm: int | None = None
    width_cm: int | None = None
    height_cm: int | None = None
    weight_g: int | None = None
    velocity_class: str | None = Field(default=None, pattern="^[ABC]$")


class SKURead(Timestamped):
    code: str
    name: str
    description: str | None
    unit_of_measure: str
    length_cm: int | None
    width_cm: int | None
    height_cm: int | None
    weight_g: int | None
    velocity_class: str | None


class LotCreate(BaseModel):
    sku_id: UUID
    lot_code: str = Field(min_length=1, max_length=64)
    expires_at: datetime | None = None


class LotRead(Timestamped):
    sku_id: UUID
    lot_code: str
    expires_at: datetime | None
