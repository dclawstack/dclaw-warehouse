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


# ── dashboard ─────────────────────────────────────────────────────────────
class InboundMetrics(BaseModel):
    open_asns: int
    open_asn_units: int
    open_receipts: int
    pending_putaway_tasks: int
    pending_putaway_units: int
    cross_dock_tasks: int


class OutboundMetrics(BaseModel):
    open_orders: int
    open_order_units: int
    in_progress_picklists: int
    open_picks: int


class InventoryMetrics(BaseModel):
    total_skus: int
    skus_in_stock: int
    total_units_on_hand: int
    low_stock_skus: int
    low_stock_examples: list[dict] = []
    top_skus: list[dict] = []


class ZoneFillRead(BaseModel):
    zone_id: UUID
    zone_code: str
    zone_kind: str
    bin_count: int
    total_capacity: int
    total_load: int
    fill_ratio: float


class DashboardAlerts(BaseModel):
    on_hold_putaway_tasks: int
    cross_dock_open: int
    near_empty_bins: int


class DashboardSnapshot(BaseModel):
    warehouse_id: UUID | None
    warehouse_count: int
    inbound: InboundMetrics
    outbound: OutboundMetrics
    inventory: InventoryMetrics
    zones: list[ZoneFillRead]
    alerts: DashboardAlerts


class BinInventoryRow(BaseModel):
    sku_id: UUID
    lot_id: UUID | None
    quantity: int


class ZoneInventoryRow(BaseModel):
    bin_id: UUID
    bin_code: str
    total_quantity: int
    sku_count: int


# ── cycle counts ──────────────────────────────────────────────────────────
class CycleCountRecord(BaseModel):
    warehouse_id: UUID
    bin_id: UUID
    sku_id: UUID
    lot_id: UUID | None = None
    counted_quantity: int = Field(ge=0)
    counted_by: str | None = None
    notes: str | None = None


class CycleCountRead(Timestamped):
    warehouse_id: UUID
    bin_id: UUID
    sku_id: UUID
    lot_id: UUID | None
    expected_quantity: int
    counted_quantity: int
    variance: int
    status: str
    counted_by: str | None
    notes: str | None
