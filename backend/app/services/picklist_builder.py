"""Build a PickList from an Order by allocating bin-level inventory.

Allocation policy
─────────────────
For each order line, walk through `inventory_levels` for that SKU and consume
quantity greedily across bins. When multiple lots exist for the same bin we
pick the earliest expiring lot first (FEFO). Bins with zero stock are skipped.

Returns the list of stop descriptors. The caller persists them as PickList
lines (so the optimizer can re-sequence them).
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory import InventoryLevel
from app.models.order import Order
from app.models.sku import Lot


@dataclass
class AllocationStop:
    order_line_id: UUID
    sku_id: UUID
    bin_id: UUID
    quantity: int


@dataclass
class AllocationResult:
    stops: list[AllocationStop]
    unfulfilled: list[tuple[UUID, int]]  # (order_line_id, missing_quantity)


async def _levels_for_sku(db: AsyncSession, sku_id: UUID) -> list[InventoryLevel]:
    stmt = select(InventoryLevel).where(
        InventoryLevel.sku_id == sku_id, InventoryLevel.quantity > 0
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def _lot_expiries(db: AsyncSession, sku_id: UUID) -> dict[UUID, str | None]:
    rows = (await db.execute(select(Lot.id, Lot.expires_at).where(Lot.sku_id == sku_id))).all()
    return {lid: exp for lid, exp in rows}


async def allocate_from_order(db: AsyncSession, order: Order) -> AllocationResult:
    stops: list[AllocationStop] = []
    unfulfilled: list[tuple[UUID, int]] = []

    for line in order.lines:
        remaining = line.quantity_ordered
        levels = await _levels_for_sku(db, line.sku_id)
        if not levels:
            unfulfilled.append((line.id, remaining))
            continue

        expiries = await _lot_expiries(db, line.sku_id)

        def sort_key(lv: InventoryLevel):
            exp = expiries.get(lv.lot_id) if lv.lot_id else None
            return (exp is None, exp, -lv.quantity)

        levels.sort(key=sort_key)
        for lv in levels:
            if remaining <= 0:
                break
            take = min(remaining, lv.quantity)
            stops.append(
                AllocationStop(
                    order_line_id=line.id,
                    sku_id=line.sku_id,
                    bin_id=lv.bin_id,
                    quantity=take,
                )
            )
            remaining -= take

        if remaining > 0:
            unfulfilled.append((line.id, remaining))

    return AllocationResult(stops=stops, unfulfilled=unfulfilled)
