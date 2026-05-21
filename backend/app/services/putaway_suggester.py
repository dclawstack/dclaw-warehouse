"""Directed-putaway location suggester.

Scores candidate bins for an inbound SKU/quantity using:
- Consolidation (existing same-SKU stock in the bin)
- Capacity headroom (capacity_units minus current load)
- Zone kind match (storage for normal flow, staging for cross-dock)
- Velocity-class affinity (A near pick face, C deep storage)

Returns the bins ranked by score, with the top one as the suggestion.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory import InventoryLevel
from app.models.sku import SKU
from app.models.warehouse import Bin, Zone


@dataclass
class BinCandidate:
    bin_id: UUID
    bin_code: str
    zone_kind: str
    aisle_num: int
    capacity_units: int
    current_load: int
    has_same_sku: bool
    score: int


def _aisle_num(aisle: str | None) -> int:
    if not aisle:
        return 0
    m = re.findall(r"\d+", aisle)
    return int(m[-1]) if m else ord(aisle[0].upper()) - ord("A") + 1


def _score(
    *,
    has_same_sku: bool,
    headroom: int,
    quantity: int,
    zone_kind: str,
    cross_dock: bool,
    aisle_num: int,
    velocity_class: str | None,
) -> int:
    score = 0
    if has_same_sku:
        score += 30
    if cross_dock:
        if zone_kind in ("staging", "shipping"):
            score += 25
        elif zone_kind == "storage":
            score -= 10
    else:
        if zone_kind == "storage":
            score += 15
        elif zone_kind in ("staging", "shipping", "receiving"):
            score -= 20
    if headroom >= quantity:
        score += 20
    elif headroom > 0:
        score += 5
    else:
        score -= 15
    if velocity_class == "A" and aisle_num > 0:
        score += max(0, 10 - aisle_num)
    elif velocity_class == "C" and aisle_num > 0:
        score += min(10, aisle_num)
    return score


async def suggest_bins(
    db: AsyncSession,
    warehouse_id: UUID,
    sku_id: UUID,
    quantity: int,
    *,
    cross_dock: bool = False,
    limit: int = 5,
) -> list[BinCandidate]:
    sku = (await db.execute(select(SKU).where(SKU.id == sku_id))).scalar_one_or_none()
    velocity = sku.velocity_class if sku else None

    bins = (
        await db.execute(
            select(Bin, Zone)
            .join(Zone, Bin.zone_id == Zone.id)
            .where(Zone.warehouse_id == warehouse_id)
        )
    ).all()
    if not bins:
        return []

    bin_ids = [b.id for b, _ in bins]
    load_rows = (
        await db.execute(
            select(InventoryLevel.bin_id, func.sum(InventoryLevel.quantity))
            .where(InventoryLevel.bin_id.in_(bin_ids))
            .group_by(InventoryLevel.bin_id)
        )
    ).all()
    load_by_bin = {bid: int(qty) for bid, qty in load_rows}

    sku_rows = (
        await db.execute(
            select(InventoryLevel.bin_id, func.sum(InventoryLevel.quantity))
            .where(InventoryLevel.bin_id.in_(bin_ids), InventoryLevel.sku_id == sku_id)
            .group_by(InventoryLevel.bin_id)
        )
    ).all()
    has_sku = {bid: True for bid, qty in sku_rows if qty > 0}

    candidates: list[BinCandidate] = []
    for b, zone in bins:
        current_load = load_by_bin.get(b.id, 0)
        capacity = b.capacity_units or 0
        headroom = capacity - current_load if capacity > 0 else quantity  # 0 means unlimited
        aisle_num = _aisle_num(b.aisle)
        score = _score(
            has_same_sku=b.id in has_sku,
            headroom=headroom,
            quantity=quantity,
            zone_kind=zone.kind,
            cross_dock=cross_dock,
            aisle_num=aisle_num,
            velocity_class=velocity,
        )
        candidates.append(
            BinCandidate(
                bin_id=b.id,
                bin_code=b.code,
                zone_kind=zone.kind,
                aisle_num=aisle_num,
                capacity_units=capacity,
                current_load=current_load,
                has_same_sku=b.id in has_sku,
                score=score,
            )
        )

    candidates.sort(key=lambda c: c.score, reverse=True)
    return candidates[:limit]
