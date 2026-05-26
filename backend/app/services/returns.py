"""Disposition suggester + return apply.

Disposition decision tree
─────────────────────────
We pick a default disposition from (condition_assessed, return_reason).
Customers can override before apply by setting `disposition` on the line.

  Condition         Reason            → Disposition
  ─────────────────────────────────────────────────
  new / sealed      *                 → restock
  like_new          wrong_item        → restock
  like_new          did_not_fit       → restock
  like_new          no_longer_wanted  → restock
  like_new          damaged|defective → dispose      (something's off)
  opened            wrong_item        → restock      (still resaleable)
  opened            did_not_fit       → restock
  opened            *                 → dispose
  damaged           *                 → repair       (worth recovering)
  destroyed         *                 → dispose
  (unknown)         *                 → dispose      (conservative default)

Apply side-effects
──────────────────
  restock → InventoryLevel += quantity at restock_bin (or any returns/
            storage bin if not specified)
  repair  → no immediate inventory change (assumes a repair queue
            consumes it; out of scope here)
  dispose → no change
  donate  → no change
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory import InventoryLevel
from app.models.returns import Return, ReturnLine
from app.models.warehouse import Bin, Zone


def suggest_disposition(condition: str | None, reason: str) -> str:
    if condition in ("new", "sealed"):
        return "restock"
    if condition == "like_new":
        if reason in ("damaged", "defective"):
            return "dispose"
        return "restock"
    if condition == "opened":
        if reason in ("wrong_item", "did_not_fit"):
            return "restock"
        return "dispose"
    if condition == "damaged":
        return "repair"
    if condition == "destroyed":
        return "dispose"
    return "dispose"


async def _default_restock_bin(db: AsyncSession, warehouse_id: UUID) -> Bin | None:
    """Pick a sensible bin when the line didn't specify one — prefer a
    'returns'-kind zone, fall back to any storage bin in the warehouse."""
    for kind in ("returns", "storage"):
        bin_ = (
            await db.execute(
                select(Bin)
                .join(Zone, Bin.zone_id == Zone.id)
                .where(Zone.warehouse_id == warehouse_id, Zone.kind == kind)
                .limit(1)
            )
        ).scalar_one_or_none()
        if bin_ is not None:
            return bin_
    return None


async def apply_return(db: AsyncSession, return_: Return) -> tuple[int, int]:
    """Execute every line's disposition. Returns (restocked_units, lines_skipped)."""
    restocked = 0
    skipped = 0
    now = datetime.now(timezone.utc)
    for line in return_.lines:
        if line.disposition is None:
            skipped += 1
            continue
        if line.applied_at is not None:
            continue
        if line.disposition == "restock":
            target_bin_id = line.restock_bin_id
            if target_bin_id is None:
                default = await _default_restock_bin(db, return_.warehouse_id)
                if default is None:
                    skipped += 1
                    continue
                target_bin_id = default.id
                line.restock_bin_id = target_bin_id
            level = (
                await db.execute(
                    select(InventoryLevel).where(
                        InventoryLevel.sku_id == line.sku_id,
                        InventoryLevel.bin_id == target_bin_id,
                        InventoryLevel.lot_id.is_(None),
                    )
                )
            ).scalar_one_or_none()
            if level is None:
                db.add(
                    InventoryLevel(
                        sku_id=line.sku_id,
                        bin_id=target_bin_id,
                        quantity=line.quantity,
                    )
                )
            else:
                level.quantity += line.quantity
            restocked += line.quantity
        # dispose / repair / donate: no inventory side-effect
        line.applied_at = now

    return_.status = "applied"
    return_.applied_at = now
    return restocked, skipped


async def summarise_returns(
    db: AsyncSession, warehouse_id: UUID | None
) -> dict:
    """Disposition counts + top reasons + restock % over all applied lines."""
    stmt = select(ReturnLine, Return).join(Return, Return.id == ReturnLine.return_id)
    if warehouse_id is not None:
        stmt = stmt.where(Return.warehouse_id == warehouse_id)
    rows = (await db.execute(stmt)).all()

    by_disposition: dict[str, int] = {}
    by_reason: dict[str, int] = {}
    total_lines = 0
    total_units = 0
    restock_units = 0
    for line, ret in rows:
        total_lines += 1
        total_units += line.quantity
        by_reason[line.return_reason] = by_reason.get(line.return_reason, 0) + 1
        if line.disposition:
            by_disposition[line.disposition] = by_disposition.get(line.disposition, 0) + 1
            if line.disposition == "restock":
                restock_units += line.quantity

    restock_rate = (restock_units / total_units) if total_units else 0.0
    top_reasons = sorted(by_reason.items(), key=lambda x: -x[1])[:5]
    return {
        "total_lines": total_lines,
        "total_units": total_units,
        "by_disposition": by_disposition,
        "restock_units": restock_units,
        "restock_rate": round(restock_rate, 3),
        "top_reasons": [{"reason": r, "count": c} for r, c in top_reasons],
    }
