"""Generate putaway tasks from a receipt — directed, with cross-dock detection."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.order import Order, OrderLine
from app.models.receiving import PutawayTask, Receipt
from app.services.putaway_suggester import suggest_bins


async def _has_open_demand(db: AsyncSession, warehouse_id: UUID, sku_id: UUID) -> bool:
    """Cross-dock check: is there an open order needing this SKU at this warehouse?"""
    stmt = (
        select(OrderLine.id)
        .join(Order, Order.id == OrderLine.order_id)
        .where(
            Order.warehouse_id == warehouse_id,
            Order.status.in_(("new", "released", "picking")),
            OrderLine.sku_id == sku_id,
            OrderLine.quantity_ordered > OrderLine.quantity_picked,
        )
        .limit(1)
    )
    return (await db.execute(stmt)).scalar_one_or_none() is not None


async def generate_putaway_tasks(
    db: AsyncSession, receipt: Receipt, *, hold_line_ids: set[UUID] | None = None
) -> list[PutawayTask]:
    """Create one PutawayTask per receipt line. Returns the new tasks (uncommitted)."""
    hold_line_ids = hold_line_ids or set()
    tasks: list[PutawayTask] = []
    for line in receipt.lines:
        on_hold = line.id in hold_line_ids
        cross_dock = (
            not on_hold
            and await _has_open_demand(db, receipt.warehouse_id, line.sku_id)
        )
        suggested_bin_id: UUID | None = line.bin_id
        if suggested_bin_id is None and not on_hold:
            suggestions = await suggest_bins(
                db,
                warehouse_id=receipt.warehouse_id,
                sku_id=line.sku_id,
                quantity=line.quantity,
                cross_dock=cross_dock,
                limit=1,
            )
            if suggestions:
                suggested_bin_id = suggestions[0].bin_id

        task = PutawayTask(
            receipt_line_id=line.id,
            sku_id=line.sku_id,
            lot_id=line.lot_id,
            suggested_bin_id=suggested_bin_id,
            quantity=line.quantity,
            status="on_hold" if on_hold else "pending",
            is_cross_dock=cross_dock,
            is_on_hold=on_hold,
        )
        tasks.append(task)
        db.add(task)
    return tasks


async def load_pending_tasks(db: AsyncSession) -> list[PutawayTask]:
    stmt = (
        select(PutawayTask)
        .where(PutawayTask.status.in_(("pending", "in_progress")))
        .order_by(PutawayTask.created_at.asc())
    )
    return list((await db.execute(stmt)).scalars().all())
