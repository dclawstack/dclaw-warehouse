"""Live ops dashboard aggregator.

One round-trip to compute every counter and short list the warehouse
dashboard renders: inbound, outbound, inventory, per-zone fill, alerts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory import InventoryLevel
from app.models.order import Order, OrderLine
from app.models.picking import PickList
from app.models.receiving import ASN, ASNLine, PutawayTask, Receipt
from app.models.sku import SKU
from app.models.warehouse import Bin, Warehouse, Zone

LOW_STOCK_THRESHOLD = 10
SAMPLE_LIMIT = 5


@dataclass
class InboundMetrics:
    open_asns: int
    open_asn_units: int
    open_receipts: int
    pending_putaway_tasks: int
    pending_putaway_units: int
    cross_dock_tasks: int


@dataclass
class OutboundMetrics:
    open_orders: int
    open_order_units: int
    in_progress_picklists: int
    open_picks: int


@dataclass
class InventoryMetrics:
    total_skus: int
    skus_in_stock: int
    total_units_on_hand: int
    low_stock_skus: int
    low_stock_examples: list[dict[str, Any]] = field(default_factory=list)
    top_skus: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class ZoneFill:
    zone_id: UUID
    zone_code: str
    zone_kind: str
    bin_count: int
    total_capacity: int
    total_load: int

    @property
    def fill_ratio(self) -> float:
        return round(self.total_load / self.total_capacity, 3) if self.total_capacity else 0.0


@dataclass
class DashboardAlerts:
    on_hold_putaway_tasks: int
    cross_dock_open: int
    near_empty_bins: int


@dataclass
class DashboardSnapshot:
    warehouse_id: UUID | None
    warehouse_count: int
    inbound: InboundMetrics
    outbound: OutboundMetrics
    inventory: InventoryMetrics
    zones: list[ZoneFill]
    alerts: DashboardAlerts


def _scope(stmt, attr, warehouse_id: UUID | None):
    if warehouse_id is None:
        return stmt
    return stmt.where(attr == warehouse_id)


async def build_snapshot(
    db: AsyncSession, warehouse_id: UUID | None = None
) -> DashboardSnapshot:
    # ── inbound ──
    open_asn_q = select(
        func.count(ASN.id),
        func.coalesce(func.sum(ASNLine.expected_quantity), 0),
    ).select_from(ASN).join(ASNLine, ASNLine.asn_id == ASN.id, isouter=True).where(
        ASN.status.in_(("pending", "in_transit"))
    )
    open_asn_q = _scope(open_asn_q, ASN.warehouse_id, warehouse_id)
    open_asn_count, open_asn_units = (await db.execute(open_asn_q)).one()

    open_receipts_q = select(func.count(Receipt.id)).where(
        Receipt.status.in_(("open", "in_progress"))
    )
    open_receipts_q = _scope(open_receipts_q, Receipt.warehouse_id, warehouse_id)
    open_receipts = (await db.execute(open_receipts_q)).scalar_one()

    pending_q = (
        select(func.count(PutawayTask.id), func.coalesce(func.sum(PutawayTask.quantity), 0))
        .where(PutawayTask.status.in_(("pending", "in_progress")))
    )
    if warehouse_id is not None:
        from app.models.receiving import ReceiptLine
        pending_q = pending_q.join(
            ReceiptLine, ReceiptLine.id == PutawayTask.receipt_line_id
        ).join(Receipt, Receipt.id == ReceiptLine.receipt_id).where(
            Receipt.warehouse_id == warehouse_id
        )
    pending_count, pending_units = (await db.execute(pending_q)).one()

    cross_q = select(func.count(PutawayTask.id)).where(
        PutawayTask.is_cross_dock.is_(True),
        PutawayTask.status.in_(("pending", "in_progress")),
    )
    cross_dock_tasks = (await db.execute(cross_q)).scalar_one()

    inbound = InboundMetrics(
        open_asns=int(open_asn_count),
        open_asn_units=int(open_asn_units),
        open_receipts=int(open_receipts),
        pending_putaway_tasks=int(pending_count),
        pending_putaway_units=int(pending_units),
        cross_dock_tasks=int(cross_dock_tasks),
    )

    # ── outbound ──
    open_orders_q = (
        select(
            func.count(Order.id.distinct()),
            func.coalesce(func.sum(OrderLine.quantity_ordered - OrderLine.quantity_picked), 0),
        )
        .select_from(Order)
        .join(OrderLine, OrderLine.order_id == Order.id, isouter=True)
        .where(Order.status.in_(("new", "released", "picking")))
    )
    open_orders_q = _scope(open_orders_q, Order.warehouse_id, warehouse_id)
    open_order_count, open_order_units = (await db.execute(open_orders_q)).one()

    pl_q = select(func.count(PickList.id)).where(PickList.status == "in_progress")
    pl_q = _scope(pl_q, PickList.warehouse_id, warehouse_id)
    in_progress_picklists = (await db.execute(pl_q)).scalar_one()

    outbound = OutboundMetrics(
        open_orders=int(open_order_count),
        open_order_units=int(open_order_units),
        in_progress_picklists=int(in_progress_picklists),
        open_picks=int(in_progress_picklists),
    )

    # ── inventory ──
    total_skus = (await db.execute(select(func.count(SKU.id)))).scalar_one()

    inv_join = (
        select(SKU.code, func.coalesce(func.sum(InventoryLevel.quantity), 0).label("qty"))
        .join(InventoryLevel, InventoryLevel.sku_id == SKU.id, isouter=True)
    )
    if warehouse_id is not None:
        inv_join = inv_join.join(Bin, Bin.id == InventoryLevel.bin_id, isouter=True).join(
            Zone, Zone.id == Bin.zone_id, isouter=True
        ).where((Zone.warehouse_id == warehouse_id) | (InventoryLevel.id.is_(None)))
    sku_rows = (await db.execute(inv_join.group_by(SKU.id, SKU.code))).all()
    total_units = sum(int(q) for _, q in sku_rows)
    skus_in_stock = sum(1 for _, q in sku_rows if q > 0)
    low_stock_rows = sorted([(c, int(q)) for c, q in sku_rows if q < LOW_STOCK_THRESHOLD], key=lambda x: x[1])
    top_rows = sorted([(c, int(q)) for c, q in sku_rows if q > 0], key=lambda x: -x[1])

    inventory = InventoryMetrics(
        total_skus=int(total_skus),
        skus_in_stock=int(skus_in_stock),
        total_units_on_hand=int(total_units),
        low_stock_skus=len(low_stock_rows),
        low_stock_examples=[
            {"code": c, "total_quantity": q} for c, q in low_stock_rows[:SAMPLE_LIMIT]
        ],
        top_skus=[
            {"code": c, "total_quantity": q} for c, q in top_rows[:SAMPLE_LIMIT]
        ],
    )

    # ── zones ──
    zones_q = select(Zone)
    if warehouse_id is not None:
        zones_q = zones_q.where(Zone.warehouse_id == warehouse_id)
    zone_rows = (await db.execute(zones_q)).scalars().all()

    bin_rows = (await db.execute(select(Bin.id, Bin.zone_id, Bin.capacity_units))).all()
    bin_by_id = {bid: (zid, cap) for bid, zid, cap in bin_rows}
    bins_by_zone: dict[UUID, list[tuple[UUID, int]]] = {}
    for bid, (zid, cap) in bin_by_id.items():
        bins_by_zone.setdefault(zid, []).append((bid, cap))

    load_rows = (
        await db.execute(
            select(InventoryLevel.bin_id, func.sum(InventoryLevel.quantity))
            .group_by(InventoryLevel.bin_id)
        )
    ).all()
    load_by_bin = {bid: int(q) for bid, q in load_rows}

    zone_fills: list[ZoneFill] = []
    for z in zone_rows:
        bins = bins_by_zone.get(z.id, [])
        capacity = sum(c for _, c in bins)
        load = sum(load_by_bin.get(bid, 0) for bid, _ in bins)
        zone_fills.append(
            ZoneFill(
                zone_id=z.id,
                zone_code=z.code,
                zone_kind=z.kind,
                bin_count=len(bins),
                total_capacity=capacity,
                total_load=load,
            )
        )

    # ── alerts ──
    on_hold_count = (
        await db.execute(select(func.count(PutawayTask.id)).where(PutawayTask.status == "on_hold"))
    ).scalar_one()
    near_empty_bins = sum(
        1 for bid, _, _ in bin_rows if 0 < load_by_bin.get(bid, 0) < 5
    )
    alerts = DashboardAlerts(
        on_hold_putaway_tasks=int(on_hold_count),
        cross_dock_open=int(cross_dock_tasks),
        near_empty_bins=int(near_empty_bins),
    )

    warehouse_count = (await db.execute(select(func.count(Warehouse.id)))).scalar_one()

    return DashboardSnapshot(
        warehouse_id=warehouse_id,
        warehouse_count=int(warehouse_count),
        inbound=inbound,
        outbound=outbound,
        inventory=inventory,
        zones=zone_fills,
        alerts=alerts,
    )
