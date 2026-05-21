from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.inventory import CycleCount, InventoryLevel
from app.models.sku import SKU, Lot
from app.models.warehouse import Bin, Warehouse, Zone
from app.schemas.inventory import (
    BinInventoryRow,
    CycleCountRead,
    CycleCountRecord,
    DashboardSnapshot,
    InventoryAdjust,
    InventoryRead,
    InventorySummary,
    ZoneInventoryRow,
)
from app.services.inventory_metrics import build_snapshot

router = APIRouter()


@router.get("/inventory", response_model=list[InventoryRead])
async def list_inventory(
    sku_id: UUID | None = None,
    bin_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[InventoryLevel]:
    stmt = select(InventoryLevel)
    if sku_id is not None:
        stmt = stmt.where(InventoryLevel.sku_id == sku_id)
    if bin_id is not None:
        stmt = stmt.where(InventoryLevel.bin_id == bin_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.post("/inventory/adjust", response_model=InventoryRead)
async def adjust_inventory(
    payload: InventoryAdjust, db: AsyncSession = Depends(get_db)
) -> InventoryLevel:
    await get_or_404(db, SKU, payload.sku_id, "SKU")
    await get_or_404(db, Bin, payload.bin_id, "Bin")
    if payload.lot_id is not None:
        await get_or_404(db, Lot, payload.lot_id, "Lot")

    stmt = select(InventoryLevel).where(
        InventoryLevel.sku_id == payload.sku_id,
        InventoryLevel.bin_id == payload.bin_id,
        InventoryLevel.lot_id == payload.lot_id,
    )
    result = await db.execute(stmt)
    level = result.scalar_one_or_none()
    if level is None:
        if payload.quantity_delta < 0:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Cannot remove stock from a non-existent inventory level",
            )
        level = InventoryLevel(
            sku_id=payload.sku_id,
            bin_id=payload.bin_id,
            lot_id=payload.lot_id,
            quantity=payload.quantity_delta,
        )
        db.add(level)
    else:
        new_qty = level.quantity + payload.quantity_delta
        if new_qty < 0:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"Cannot reduce inventory below zero (current={level.quantity}, delta={payload.quantity_delta})",
            )
        level.quantity = new_qty

    await db.commit()
    await db.refresh(level)
    return level


@router.get("/inventory/dashboard", response_model=DashboardSnapshot)
async def inventory_dashboard(
    warehouse_id: UUID | None = None, db: AsyncSession = Depends(get_db)
) -> DashboardSnapshot:
    if warehouse_id is not None:
        await get_or_404(db, Warehouse, warehouse_id, "Warehouse")
    snap = await build_snapshot(db, warehouse_id)
    return DashboardSnapshot.model_validate(snap, from_attributes=True)


@router.get("/inventory/by-bin/{bin_id}", response_model=list[BinInventoryRow])
async def inventory_by_bin(
    bin_id: UUID, db: AsyncSession = Depends(get_db)
) -> list[BinInventoryRow]:
    await get_or_404(db, Bin, bin_id, "Bin")
    rows = (
        await db.execute(
            select(InventoryLevel.sku_id, InventoryLevel.lot_id, InventoryLevel.quantity)
            .where(InventoryLevel.bin_id == bin_id)
        )
    ).all()
    return [
        BinInventoryRow(sku_id=sid, lot_id=lid, quantity=int(q)) for sid, lid, q in rows
    ]


@router.get("/inventory/by-zone/{zone_id}", response_model=list[ZoneInventoryRow])
async def inventory_by_zone(
    zone_id: UUID, db: AsyncSession = Depends(get_db)
) -> list[ZoneInventoryRow]:
    await get_or_404(db, Zone, zone_id, "Zone")
    bins = (await db.execute(select(Bin).where(Bin.zone_id == zone_id))).scalars().all()
    bin_ids = [b.id for b in bins]
    out: list[ZoneInventoryRow] = []
    if not bin_ids:
        return out
    agg = (
        await db.execute(
            select(
                InventoryLevel.bin_id,
                func.coalesce(func.sum(InventoryLevel.quantity), 0),
                func.count(InventoryLevel.sku_id.distinct()),
            )
            .where(InventoryLevel.bin_id.in_(bin_ids))
            .group_by(InventoryLevel.bin_id)
        )
    ).all()
    by_bin = {bid: (int(q), int(skus)) for bid, q, skus in agg}
    for b in bins:
        q, skus = by_bin.get(b.id, (0, 0))
        out.append(ZoneInventoryRow(bin_id=b.id, bin_code=b.code, total_quantity=q, sku_count=skus))
    out.sort(key=lambda r: -r.total_quantity)
    return out


# ── cycle counts ──────────────────────────────────────────────────────────
@router.post(
    "/cycle-counts", response_model=CycleCountRead, status_code=status.HTTP_201_CREATED
)
async def record_cycle_count(
    payload: CycleCountRecord, db: AsyncSession = Depends(get_db)
) -> CycleCount:
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    await get_or_404(db, Bin, payload.bin_id, "Bin")
    await get_or_404(db, SKU, payload.sku_id, "SKU")
    if payload.lot_id is not None:
        await get_or_404(db, Lot, payload.lot_id, "Lot")

    level_stmt = select(InventoryLevel).where(
        InventoryLevel.sku_id == payload.sku_id,
        InventoryLevel.bin_id == payload.bin_id,
        InventoryLevel.lot_id == payload.lot_id,
    )
    level = (await db.execute(level_stmt)).scalar_one_or_none()
    expected = level.quantity if level else 0

    count = CycleCount(
        warehouse_id=payload.warehouse_id,
        bin_id=payload.bin_id,
        sku_id=payload.sku_id,
        lot_id=payload.lot_id,
        expected_quantity=expected,
        counted_quantity=payload.counted_quantity,
        variance=payload.counted_quantity - expected,
        counted_by=payload.counted_by,
        notes=payload.notes,
    )
    db.add(count)
    await db.commit()
    await db.refresh(count)
    return count


@router.post("/cycle-counts/{count_id}/apply", response_model=CycleCountRead)
async def apply_cycle_count(
    count_id: UUID, db: AsyncSession = Depends(get_db)
) -> CycleCount:
    count = await get_or_404(db, CycleCount, count_id, "Cycle count")
    if count.status != "recorded":
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Cycle count is already {count.status}"
        )
    level_stmt = select(InventoryLevel).where(
        InventoryLevel.sku_id == count.sku_id,
        InventoryLevel.bin_id == count.bin_id,
        InventoryLevel.lot_id == count.lot_id,
    )
    level = (await db.execute(level_stmt)).scalar_one_or_none()
    if level is None:
        if count.counted_quantity > 0:
            level = InventoryLevel(
                sku_id=count.sku_id,
                bin_id=count.bin_id,
                lot_id=count.lot_id,
                quantity=count.counted_quantity,
            )
            db.add(level)
    else:
        level.quantity = count.counted_quantity
    count.status = "applied"
    await db.commit()
    await db.refresh(count)
    return count


@router.post("/cycle-counts/{count_id}/dismiss", response_model=CycleCountRead)
async def dismiss_cycle_count(
    count_id: UUID, db: AsyncSession = Depends(get_db)
) -> CycleCount:
    count = await get_or_404(db, CycleCount, count_id, "Cycle count")
    if count.status != "recorded":
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Cycle count is already {count.status}"
        )
    count.status = "dismissed"
    await db.commit()
    await db.refresh(count)
    return count


@router.get("/cycle-counts", response_model=list[CycleCountRead])
async def list_cycle_counts(
    status_filter: str | None = None, db: AsyncSession = Depends(get_db)
) -> list[CycleCount]:
    stmt = select(CycleCount).order_by(CycleCount.created_at.desc())
    if status_filter is not None:
        stmt = stmt.where(CycleCount.status == status_filter)
    return list((await db.execute(stmt)).scalars().all())


@router.get("/inventory/summary/{sku_id}", response_model=InventorySummary)
async def inventory_summary(
    sku_id: UUID, db: AsyncSession = Depends(get_db)
) -> InventorySummary:
    await get_or_404(db, SKU, sku_id, "SKU")
    stmt = select(
        func.coalesce(func.sum(InventoryLevel.quantity), 0),
        func.count(func.distinct(InventoryLevel.bin_id)),
    ).where(InventoryLevel.sku_id == sku_id)
    result = await db.execute(stmt)
    total, bin_count = result.one()
    return InventorySummary(sku_id=sku_id, total_quantity=int(total), bin_count=int(bin_count))
