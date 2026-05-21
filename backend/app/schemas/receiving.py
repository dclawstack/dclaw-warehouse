from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Timestamped


class ASNLineCreate(BaseModel):
    sku_id: UUID
    expected_quantity: int = Field(gt=0)


class ASNLineRead(Timestamped):
    asn_id: UUID
    sku_id: UUID
    expected_quantity: int


class ASNCreate(BaseModel):
    reference: str = Field(min_length=1, max_length=64)
    supplier_name: str = Field(min_length=1, max_length=255)
    warehouse_id: UUID
    expected_at: datetime | None = None
    lines: list[ASNLineCreate] = Field(default_factory=list)


class ASNUpdate(BaseModel):
    status: str | None = None
    expected_at: datetime | None = None


class ASNRead(Timestamped):
    reference: str
    supplier_name: str
    warehouse_id: UUID
    expected_at: datetime | None
    status: str
    lines: list[ASNLineRead]


class ReceiptLineCreate(BaseModel):
    sku_id: UUID
    lot_id: UUID | None = None
    bin_id: UUID | None = None
    quantity: int = Field(gt=0)


class ReceiptLineRead(Timestamped):
    receipt_id: UUID
    sku_id: UUID
    lot_id: UUID | None
    bin_id: UUID | None
    quantity: int


class ReceiptCreate(BaseModel):
    reference: str = Field(min_length=1, max_length=64)
    warehouse_id: UUID
    asn_id: UUID | None = None
    lines: list[ReceiptLineCreate] = Field(default_factory=list)


class ReceiptUpdate(BaseModel):
    status: str | None = None
    received_at: datetime | None = None


class ReceiptRead(Timestamped):
    reference: str
    asn_id: UUID | None
    warehouse_id: UUID
    status: str
    received_at: datetime | None
    lines: list[ReceiptLineRead]
