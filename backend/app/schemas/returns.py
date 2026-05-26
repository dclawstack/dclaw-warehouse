from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Timestamped


class ReturnLineCreate(BaseModel):
    sku_id: UUID
    quantity: int = Field(gt=0)
    return_reason: str = Field(default="other", max_length=32)
    condition_reported: str | None = Field(default=None, max_length=32)
    order_line_id: UUID | None = None
    notes: str | None = None


class ReturnCreate(BaseModel):
    reference: str = Field(min_length=1, max_length=64)
    warehouse_id: UUID
    order_id: UUID | None = None
    customer_name: str | None = None
    customer_notes: str | None = None
    lines: list[ReturnLineCreate] = Field(default_factory=list, min_length=1)


class ReturnLineInspect(BaseModel):
    line_id: UUID
    condition_assessed: str = Field(max_length=32)
    disposition: str | None = Field(default=None, pattern="^(restock|dispose|repair|donate)$")
    restock_bin_id: UUID | None = None
    notes: str | None = None


class InspectRequest(BaseModel):
    lines: list[ReturnLineInspect] = Field(min_length=1)


class ReturnLineRead(Timestamped):
    return_id: UUID
    order_line_id: UUID | None
    sku_id: UUID
    quantity: int
    return_reason: str
    condition_reported: str | None
    condition_assessed: str | None
    disposition: str | None
    restock_bin_id: UUID | None
    notes: str | None
    applied_at: datetime | None


class ReturnRead(Timestamped):
    reference: str
    warehouse_id: UUID
    order_id: UUID | None
    customer_name: str | None
    customer_notes: str | None
    status: str
    applied_at: datetime | None
    lines: list[ReturnLineRead]


class SuggestDispositionRequest(BaseModel):
    condition: str | None = None
    reason: str


class SuggestDispositionResponse(BaseModel):
    disposition: str


class ApplyResult(BaseModel):
    return_id: UUID
    status: str
    restocked_units: int
    lines_skipped: int


class ReturnReasonCount(BaseModel):
    reason: str
    count: int


class ReturnsStats(BaseModel):
    total_lines: int
    total_units: int
    by_disposition: dict[str, int]
    restock_units: int
    restock_rate: float
    top_reasons: list[ReturnReasonCount]
