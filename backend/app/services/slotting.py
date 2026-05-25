"""ABC velocity classification + re-slotting suggestions.

Velocity classification
───────────────────────
Counts picked units per SKU over a lookback window. Ranks SKUs by total
picked. Top 20% → A, next 30% → B, rest → C. SKUs with zero picks are C.
Updates SKU.velocity_class in place.

Re-slotting suggestion
──────────────────────
For each (sku, bin) inventory level in a warehouse:
- Map the bin's aisle to a 0..1 normalised position (low aisle = near pick face).
- Compute a per-class penalty for the bin's position:
    A in aisle > 0.3 of max = penalty
    C in aisle < 0.6 of max = penalty
- If penalty > 0, search the same warehouse for a better-fitting bin
  (same zone kind, capacity headroom ≥ quantity, more appropriate aisle).
- Score = current_penalty − target_penalty (units of "aisle slots saved",
  weighted ×10 to match the route optimizer's aisle cost).

Suggestions are persisted as SlottingMove rows with status=suggested.
Re-running clears previous suggestions for the warehouse (status=suggested
only — accepted/applied/dismissed are kept as history).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory import InventoryLevel
from app.models.picking import PickList, PickListLine
from app.models.sku import SKU
from app.models.slotting import SlottingMove
from app.models.warehouse import Bin, Zone

DEFAULT_LOOKBACK_DAYS = 30
A_TOP_PCT = 0.20
B_NEXT_PCT = 0.30
AISLE_WEIGHT = 10


@dataclass
class ABCResult:
    total_skus: int
    skus_classified: int
    a_count: int
    b_count: int
    c_count: int
    lookback_days: int


def _aisle_num(aisle: str | None) -> int:
    if not aisle:
        return 0
    nums = re.findall(r"\d+", aisle)
    if nums:
        return int(nums[-1])
    return ord(aisle[0].upper()) - ord("A") + 1


async def analyze_abc(
    db: AsyncSession,
    *,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
    now: datetime | None = None,
) -> ABCResult:
    now = now or datetime.now(timezone.utc)
    window_start = now - timedelta(days=lookback_days)

    pick_rows = (
        await db.execute(
            select(PickListLine.sku_id, func.coalesce(func.sum(PickListLine.picked_quantity), 0))
            .join(PickList, PickList.id == PickListLine.picklist_id)
            .where(
                PickList.status == "complete",
                PickList.updated_at >= window_start,
            )
            .group_by(PickListLine.sku_id)
        )
    ).all()
    picks_by_sku: dict[UUID, int] = {sid: int(q) for sid, q in pick_rows if int(q) > 0}

    skus = (await db.execute(select(SKU))).scalars().all()
    total = len(skus)

    ranked = sorted(skus, key=lambda s: -picks_by_sku.get(s.id, 0))
    if not ranked:
        return ABCResult(
            total_skus=0,
            skus_classified=0,
            a_count=0,
            b_count=0,
            c_count=0,
            lookback_days=lookback_days,
        )

    a_cut = max(1, int(total * A_TOP_PCT)) if picks_by_sku else 0
    b_cut = a_cut + max(0, int(total * B_NEXT_PCT)) if picks_by_sku else 0

    a_count = b_count = c_count = 0
    for i, sku in enumerate(ranked):
        if picks_by_sku.get(sku.id, 0) == 0:
            sku.velocity_class = "C"
            c_count += 1
        elif i < a_cut:
            sku.velocity_class = "A"
            a_count += 1
        elif i < b_cut:
            sku.velocity_class = "B"
            b_count += 1
        else:
            sku.velocity_class = "C"
            c_count += 1

    await db.commit()
    return ABCResult(
        total_skus=total,
        skus_classified=total,
        a_count=a_count,
        b_count=b_count,
        c_count=c_count,
        lookback_days=lookback_days,
    )


@dataclass
class _BinInfo:
    bin: Bin
    zone_kind: str
    aisle: int
    capacity: int
    current_load: int


def _class_penalty(velocity_class: str, norm_aisle: float) -> int:
    """Penalty (in arbitrary 'distance' units) for placing a class of SKU at this aisle position.

    norm_aisle in [0, 1] where 0 = pick face, 1 = deep storage.
    """
    if velocity_class == "A":
        # Want low aisle. Penalty climbs as aisle increases past 0.3.
        return max(0, int((norm_aisle - 0.3) * 10 * AISLE_WEIGHT))
    if velocity_class == "C":
        # Want high aisle. Penalty climbs as aisle decreases below 0.6.
        return max(0, int((0.6 - norm_aisle) * 10 * AISLE_WEIGHT))
    return 0


async def _bins_in_warehouse(db: AsyncSession, warehouse_id: UUID) -> list[_BinInfo]:
    rows = (
        await db.execute(
            select(Bin, Zone)
            .join(Zone, Bin.zone_id == Zone.id)
            .where(Zone.warehouse_id == warehouse_id)
        )
    ).all()
    if not rows:
        return []
    bin_ids = [b.id for b, _ in rows]
    load_rows = (
        await db.execute(
            select(InventoryLevel.bin_id, func.sum(InventoryLevel.quantity))
            .where(InventoryLevel.bin_id.in_(bin_ids))
            .group_by(InventoryLevel.bin_id)
        )
    ).all()
    load_by_bin = {bid: int(q) for bid, q in load_rows}

    out: list[_BinInfo] = []
    for b, z in rows:
        out.append(
            _BinInfo(
                bin=b,
                zone_kind=z.kind,
                aisle=_aisle_num(b.aisle),
                capacity=b.capacity_units or 0,
                current_load=load_by_bin.get(b.id, 0),
            )
        )
    return out


@dataclass
class MoveSuggestion:
    sku_id: UUID
    source_bin_id: UUID
    target_bin_id: UUID
    quantity: int
    score: int
    reason: str


async def suggest_moves(
    db: AsyncSession, warehouse_id: UUID, *, limit: int = 50
) -> list[MoveSuggestion]:
    bins = await _bins_in_warehouse(db, warehouse_id)
    storage = [b for b in bins if b.zone_kind == "storage"]
    if not storage:
        return []
    max_aisle = max(b.aisle for b in storage) or 1

    bin_by_id = {b.bin.id: b for b in bins}
    level_rows = (
        await db.execute(
            select(InventoryLevel, SKU)
            .join(SKU, SKU.id == InventoryLevel.sku_id)
            .where(
                InventoryLevel.bin_id.in_([b.bin.id for b in bins]),
                InventoryLevel.quantity > 0,
                SKU.velocity_class.in_(("A", "C")),
            )
        )
    ).all()

    suggestions: list[MoveSuggestion] = []
    for level, sku in level_rows:
        source = bin_by_id.get(level.bin_id)
        if source is None or source.zone_kind != "storage":
            continue
        source_norm = source.aisle / max_aisle if max_aisle else 0.0
        current_penalty = _class_penalty(sku.velocity_class, source_norm)
        if current_penalty == 0:
            continue

        best_target: _BinInfo | None = None
        best_penalty = current_penalty
        for cand in storage:
            if cand.bin.id == source.bin.id:
                continue
            if cand.capacity > 0 and (cand.capacity - cand.current_load) < level.quantity:
                continue
            cand_norm = cand.aisle / max_aisle if max_aisle else 0.0
            cand_penalty = _class_penalty(sku.velocity_class, cand_norm)
            if cand_penalty < best_penalty:
                best_penalty = cand_penalty
                best_target = cand

        if best_target is None:
            continue
        score = current_penalty - best_penalty
        suggestions.append(
            MoveSuggestion(
                sku_id=sku.id,
                source_bin_id=source.bin.id,
                target_bin_id=best_target.bin.id,
                quantity=level.quantity,
                score=score,
                reason=(
                    f"velocity={sku.velocity_class}, "
                    f"aisle {source.bin.aisle} → {best_target.bin.aisle}"
                ),
            )
        )

    suggestions.sort(key=lambda s: -s.score)
    return suggestions[:limit]


async def refresh_suggestions(
    db: AsyncSession, warehouse_id: UUID, *, limit: int = 50
) -> list[SlottingMove]:
    """Clear current `suggested` moves for the warehouse and rewrite them."""
    await db.execute(
        delete(SlottingMove).where(
            SlottingMove.warehouse_id == warehouse_id,
            SlottingMove.status == "suggested",
        )
    )
    new_suggestions = await suggest_moves(db, warehouse_id, limit=limit)
    persisted: list[SlottingMove] = []
    for s in new_suggestions:
        m = SlottingMove(
            warehouse_id=warehouse_id,
            sku_id=s.sku_id,
            source_bin_id=s.source_bin_id,
            target_bin_id=s.target_bin_id,
            quantity=s.quantity,
            score=s.score,
            reason=s.reason,
        )
        db.add(m)
        persisted.append(m)
    await db.commit()
    for m in persisted:
        await db.refresh(m)
    return persisted


async def apply_move(db: AsyncSession, move: SlottingMove) -> None:
    """Transfer `move.quantity` from source bin to target bin for this SKU.

    Operates on the lot=None inventory tier — matches what `suggest_moves`
    queries. If you want per-lot moves, extend the SlottingMove model to
    carry lot_id and update both the suggester and this function.
    """
    src = (
        await db.execute(
            select(InventoryLevel).where(
                InventoryLevel.sku_id == move.sku_id,
                InventoryLevel.bin_id == move.source_bin_id,
                InventoryLevel.lot_id.is_(None),
            )
        )
    ).scalar_one_or_none()
    if src is None or src.quantity < move.quantity:
        raise ValueError("Source bin no longer has enough stock to apply this move")

    src.quantity -= move.quantity

    dst = (
        await db.execute(
            select(InventoryLevel).where(
                InventoryLevel.sku_id == move.sku_id,
                InventoryLevel.bin_id == move.target_bin_id,
                InventoryLevel.lot_id.is_(None),
            )
        )
    ).scalar_one_or_none()
    if dst is None:
        dst = InventoryLevel(
            sku_id=move.sku_id,
            bin_id=move.target_bin_id,
            lot_id=None,
            quantity=move.quantity,
        )
        db.add(dst)
    else:
        dst.quantity += move.quantity

    move.status = "applied"
    move.applied_at = datetime.now(timezone.utc)
