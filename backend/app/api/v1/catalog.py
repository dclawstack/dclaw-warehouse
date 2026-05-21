from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.sku import SKU, Lot
from app.schemas.sku import LotCreate, LotRead, SKUCreate, SKURead, SKUUpdate

router = APIRouter()


# ── SKUs ──────────────────────────────────────────────────────────────────
@router.post("/skus", response_model=SKURead, status_code=status.HTTP_201_CREATED)
async def create_sku(payload: SKUCreate, db: AsyncSession = Depends(get_db)) -> SKU:
    obj = SKU(**payload.model_dump())
    db.add(obj)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "SKU code already exists")
    await db.refresh(obj)
    return obj


@router.get("/skus", response_model=list[SKURead])
async def list_skus(db: AsyncSession = Depends(get_db)) -> list[SKU]:
    result = await db.execute(select(SKU).order_by(SKU.created_at.desc()))
    return list(result.scalars().all())


@router.get("/skus/{sku_id}", response_model=SKURead)
async def get_sku(sku_id: UUID, db: AsyncSession = Depends(get_db)) -> SKU:
    return await get_or_404(db, SKU, sku_id, "SKU")


@router.patch("/skus/{sku_id}", response_model=SKURead)
async def update_sku(
    sku_id: UUID, payload: SKUUpdate, db: AsyncSession = Depends(get_db)
) -> SKU:
    obj = await get_or_404(db, SKU, sku_id, "SKU")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/skus/{sku_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_sku(sku_id: UUID, db: AsyncSession = Depends(get_db)) -> None:
    obj = await get_or_404(db, SKU, sku_id, "SKU")
    await db.delete(obj)
    await db.commit()


# ── Lots ──────────────────────────────────────────────────────────────────
@router.post("/lots", response_model=LotRead, status_code=status.HTTP_201_CREATED)
async def create_lot(payload: LotCreate, db: AsyncSession = Depends(get_db)) -> Lot:
    await get_or_404(db, SKU, payload.sku_id, "SKU")
    obj = Lot(**payload.model_dump())
    db.add(obj)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Lot code already exists for this SKU")
    await db.refresh(obj)
    return obj


@router.get("/lots", response_model=list[LotRead])
async def list_lots(
    sku_id: UUID | None = None, db: AsyncSession = Depends(get_db)
) -> list[Lot]:
    stmt = select(Lot).order_by(Lot.created_at.desc())
    if sku_id is not None:
        stmt = stmt.where(Lot.sku_id == sku_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/lots/{lot_id}", response_model=LotRead)
async def get_lot(lot_id: UUID, db: AsyncSession = Depends(get_db)) -> Lot:
    return await get_or_404(db, Lot, lot_id, "Lot")
