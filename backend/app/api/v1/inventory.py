from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.inventory import InventoryLevel
from app.models.sku import SKU, Lot
from app.models.warehouse import Bin
from app.schemas.inventory import InventoryAdjust, InventoryRead, InventorySummary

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
