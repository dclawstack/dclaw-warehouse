from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.order import Order, OrderLine
from app.models.picking import PickList, PickListLine
from app.models.sku import SKU
from app.models.warehouse import Bin, Warehouse
from app.schemas.picking import (
    PickListCreate,
    PickListRead,
    PickListUpdate,
    PickRecord,
)

router = APIRouter()


async def _load_picklist(db: AsyncSession, picklist_id: UUID) -> PickList:
    stmt = (
        select(PickList)
        .where(PickList.id == picklist_id)
        .options(selectinload(PickList.lines))
    )
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "PickList not found")
    return obj


@router.post("/picklists", response_model=PickListRead, status_code=status.HTTP_201_CREATED)
async def create_picklist(
    payload: PickListCreate, db: AsyncSession = Depends(get_db)
) -> PickList:
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    if payload.order_id is not None:
        await get_or_404(db, Order, payload.order_id, "Order")
    for line in payload.lines:
        await get_or_404(db, SKU, line.sku_id, "SKU")
        if line.bin_id is not None:
            await get_or_404(db, Bin, line.bin_id, "Bin")
        if line.order_line_id is not None:
            await get_or_404(db, OrderLine, line.order_line_id, "OrderLine")

    picklist = PickList(
        reference=payload.reference,
        warehouse_id=payload.warehouse_id,
        order_id=payload.order_id,
        assigned_to=payload.assigned_to,
        strategy=payload.strategy,
    )
    for line in payload.lines:
        picklist.lines.append(
            PickListLine(
                sku_id=line.sku_id,
                bin_id=line.bin_id,
                order_line_id=line.order_line_id,
                quantity=line.quantity,
                sequence=line.sequence,
            )
        )
    db.add(picklist)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "PickList reference already exists")
    return await _load_picklist(db, picklist.id)


@router.get("/picklists", response_model=list[PickListRead])
async def list_picklists(
    status_filter: str | None = None,
    assigned_to: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[PickList]:
    stmt = (
        select(PickList)
        .order_by(PickList.created_at.desc())
        .options(selectinload(PickList.lines))
    )
    if status_filter is not None:
        stmt = stmt.where(PickList.status == status_filter)
    if assigned_to is not None:
        stmt = stmt.where(PickList.assigned_to == assigned_to)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/picklists/{picklist_id}", response_model=PickListRead)
async def get_picklist(picklist_id: UUID, db: AsyncSession = Depends(get_db)) -> PickList:
    return await _load_picklist(db, picklist_id)


@router.patch("/picklists/{picklist_id}", response_model=PickListRead)
async def update_picklist(
    picklist_id: UUID, payload: PickListUpdate, db: AsyncSession = Depends(get_db)
) -> PickList:
    obj = await _load_picklist(db, picklist_id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    return await _load_picklist(db, picklist_id)


@router.post("/picklists/{picklist_id}/record", response_model=PickListRead)
async def record_pick(
    picklist_id: UUID, payload: PickRecord, db: AsyncSession = Depends(get_db)
) -> PickList:
    """Record a quantity picked against one line. Caller can call repeatedly."""
    picklist = await _load_picklist(db, picklist_id)
    line = next((l for l in picklist.lines if l.id == payload.picklist_line_id), None)
    if line is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "PickList line not found in this list")
    if payload.picked_quantity > line.quantity:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Cannot pick more than requested (requested={line.quantity})",
        )
    line.picked_quantity = payload.picked_quantity

    if all(l.picked_quantity >= l.quantity for l in picklist.lines):
        picklist.status = "complete"
    elif any(l.picked_quantity > 0 for l in picklist.lines):
        picklist.status = "in_progress"

    await db.commit()
    return await _load_picklist(db, picklist_id)
