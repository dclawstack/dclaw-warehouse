from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.warehouse import Bin, Warehouse, Zone
from app.schemas.warehouse import (
    BinCreate,
    BinRead,
    BinUpdate,
    WarehouseCreate,
    WarehouseRead,
    WarehouseUpdate,
    ZoneCreate,
    ZoneRead,
    ZoneUpdate,
)

router = APIRouter()


# ── Warehouses ────────────────────────────────────────────────────────────
@router.post("/warehouses", response_model=WarehouseRead, status_code=status.HTTP_201_CREATED)
async def create_warehouse(
    payload: WarehouseCreate, db: AsyncSession = Depends(get_db)
) -> Warehouse:
    obj = Warehouse(**payload.model_dump())
    db.add(obj)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Warehouse code already exists")
    await db.refresh(obj)
    return obj


@router.get("/warehouses", response_model=list[WarehouseRead])
async def list_warehouses(db: AsyncSession = Depends(get_db)) -> list[Warehouse]:
    result = await db.execute(select(Warehouse).order_by(Warehouse.created_at.desc()))
    return list(result.scalars().all())


@router.get("/warehouses/{warehouse_id}", response_model=WarehouseRead)
async def get_warehouse(warehouse_id: UUID, db: AsyncSession = Depends(get_db)) -> Warehouse:
    return await get_or_404(db, Warehouse, warehouse_id, "Warehouse")


@router.patch("/warehouses/{warehouse_id}", response_model=WarehouseRead)
async def update_warehouse(
    warehouse_id: UUID, payload: WarehouseUpdate, db: AsyncSession = Depends(get_db)
) -> Warehouse:
    obj = await get_or_404(db, Warehouse, warehouse_id, "Warehouse")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/warehouses/{warehouse_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_warehouse(warehouse_id: UUID, db: AsyncSession = Depends(get_db)) -> None:
    obj = await get_or_404(db, Warehouse, warehouse_id, "Warehouse")
    await db.delete(obj)
    await db.commit()


# ── Zones ─────────────────────────────────────────────────────────────────
@router.post("/zones", response_model=ZoneRead, status_code=status.HTTP_201_CREATED)
async def create_zone(payload: ZoneCreate, db: AsyncSession = Depends(get_db)) -> Zone:
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    obj = Zone(**payload.model_dump())
    db.add(obj)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Zone code already exists in this warehouse")
    await db.refresh(obj)
    return obj


@router.get("/zones", response_model=list[ZoneRead])
async def list_zones(
    warehouse_id: UUID | None = None, db: AsyncSession = Depends(get_db)
) -> list[Zone]:
    stmt = select(Zone).order_by(Zone.created_at.desc())
    if warehouse_id is not None:
        stmt = stmt.where(Zone.warehouse_id == warehouse_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/zones/{zone_id}", response_model=ZoneRead)
async def get_zone(zone_id: UUID, db: AsyncSession = Depends(get_db)) -> Zone:
    return await get_or_404(db, Zone, zone_id, "Zone")


@router.patch("/zones/{zone_id}", response_model=ZoneRead)
async def update_zone(
    zone_id: UUID, payload: ZoneUpdate, db: AsyncSession = Depends(get_db)
) -> Zone:
    obj = await get_or_404(db, Zone, zone_id, "Zone")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/zones/{zone_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_zone(zone_id: UUID, db: AsyncSession = Depends(get_db)) -> None:
    obj = await get_or_404(db, Zone, zone_id, "Zone")
    await db.delete(obj)
    await db.commit()


# ── Bins ──────────────────────────────────────────────────────────────────
@router.post("/bins", response_model=BinRead, status_code=status.HTTP_201_CREATED)
async def create_bin(payload: BinCreate, db: AsyncSession = Depends(get_db)) -> Bin:
    await get_or_404(db, Zone, payload.zone_id, "Zone")
    obj = Bin(**payload.model_dump())
    db.add(obj)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Bin code already exists in this zone")
    await db.refresh(obj)
    return obj


@router.get("/bins", response_model=list[BinRead])
async def list_bins(
    zone_id: UUID | None = None, db: AsyncSession = Depends(get_db)
) -> list[Bin]:
    stmt = select(Bin).order_by(Bin.created_at.desc())
    if zone_id is not None:
        stmt = stmt.where(Bin.zone_id == zone_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/bins/{bin_id}", response_model=BinRead)
async def get_bin(bin_id: UUID, db: AsyncSession = Depends(get_db)) -> Bin:
    return await get_or_404(db, Bin, bin_id, "Bin")


@router.patch("/bins/{bin_id}", response_model=BinRead)
async def update_bin(
    bin_id: UUID, payload: BinUpdate, db: AsyncSession = Depends(get_db)
) -> Bin:
    obj = await get_or_404(db, Bin, bin_id, "Bin")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/bins/{bin_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bin(bin_id: UUID, db: AsyncSession = Depends(get_db)) -> None:
    obj = await get_or_404(db, Bin, bin_id, "Bin")
    await db.delete(obj)
    await db.commit()
