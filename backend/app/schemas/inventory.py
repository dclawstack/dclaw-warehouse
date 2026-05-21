from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Timestamped


class InventoryAdjust(BaseModel):
    sku_id: UUID
    bin_id: UUID
    lot_id: UUID | None = None
    quantity_delta: int = Field(description="Positive to add stock, negative to consume.")


class InventoryRead(Timestamped):
    sku_id: UUID
    bin_id: UUID
    lot_id: UUID | None
    quantity: int


class InventorySummary(BaseModel):
    sku_id: UUID
    total_quantity: int
    bin_count: int
