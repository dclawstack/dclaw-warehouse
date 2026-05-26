from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.order import Order
from app.models.returns import Return, ReturnLine
from app.models.sku import SKU
from app.models.warehouse import Bin, Warehouse
from app.schemas.returns import (
    ApplyResult,
    InspectRequest,
    ReturnCreate,
    ReturnRead,
    ReturnsStats,
    SuggestDispositionRequest,
    SuggestDispositionResponse,
)
from app.services.returns import apply_return, suggest_disposition, summarise_returns

router = APIRouter()


async def _load_return(db: AsyncSession, return_id: UUID) -> Return:
    stmt = (
        select(Return).where(Return.id == return_id).options(selectinload(Return.lines))
    )
    obj = (await db.execute(stmt)).scalar_one_or_none()
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Return not found")
    return obj


@router.post("/returns", response_model=ReturnRead, status_code=status.HTTP_201_CREATED)
async def create_return(payload: ReturnCreate, db: AsyncSession = Depends(get_db)) -> Return:
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    if payload.order_id is not None:
        await get_or_404(db, Order, payload.order_id, "Order")
    for line in payload.lines:
        await get_or_404(db, SKU, line.sku_id, "SKU")

    obj = Return(
        reference=payload.reference,
        warehouse_id=payload.warehouse_id,
        order_id=payload.order_id,
        customer_name=payload.customer_name,
        customer_notes=payload.customer_notes,
    )
    for line in payload.lines:
        obj.lines.append(
            ReturnLine(
                sku_id=line.sku_id,
                quantity=line.quantity,
                return_reason=line.return_reason,
                condition_reported=line.condition_reported,
                order_line_id=line.order_line_id,
                notes=line.notes,
            )
        )
    db.add(obj)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Return reference already exists")
    return await _load_return(db, obj.id)


@router.get("/returns", response_model=list[ReturnRead])
async def list_returns(
    warehouse_id: UUID | None = None,
    status_filter: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[Return]:
    stmt = (
        select(Return)
        .order_by(Return.created_at.desc())
        .options(selectinload(Return.lines))
    )
    if warehouse_id is not None:
        stmt = stmt.where(Return.warehouse_id == warehouse_id)
    if status_filter is not None:
        stmt = stmt.where(Return.status == status_filter)
    return list((await db.execute(stmt)).scalars().all())


@router.get("/returns/{return_id}", response_model=ReturnRead)
async def get_return(return_id: UUID, db: AsyncSession = Depends(get_db)) -> Return:
    return await _load_return(db, return_id)


@router.post("/returns/{return_id}/inspect", response_model=ReturnRead)
async def inspect(
    return_id: UUID, payload: InspectRequest, db: AsyncSession = Depends(get_db)
) -> Return:
    ret = await _load_return(db, return_id)
    if ret.status in ("applied", "cancelled"):
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Cannot inspect a {ret.status} return"
        )
    lines_by_id = {l.id: l for l in ret.lines}
    for entry in payload.lines:
        line = lines_by_id.get(entry.line_id)
        if line is None:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND,
                f"Line {entry.line_id} does not belong to this return",
            )
        line.condition_assessed = entry.condition_assessed
        if entry.disposition is not None:
            line.disposition = entry.disposition
        else:
            line.disposition = suggest_disposition(
                entry.condition_assessed, line.return_reason
            )
        if entry.restock_bin_id is not None:
            await get_or_404(db, Bin, entry.restock_bin_id, "Bin")
            line.restock_bin_id = entry.restock_bin_id
        if entry.notes is not None:
            line.notes = entry.notes
    ret.status = "inspecting"
    await db.commit()
    return await _load_return(db, return_id)


@router.post("/returns/{return_id}/apply", response_model=ApplyResult)
async def apply(return_id: UUID, db: AsyncSession = Depends(get_db)) -> ApplyResult:
    ret = await _load_return(db, return_id)
    if ret.status == "applied":
        raise HTTPException(status.HTTP_409_CONFLICT, "Return already applied")
    if ret.status == "cancelled":
        raise HTTPException(status.HTTP_409_CONFLICT, "Return is cancelled")
    if not any(l.disposition for l in ret.lines):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "No lines have a disposition — inspect first"
        )
    restocked, skipped = await apply_return(db, ret)
    await db.commit()
    return ApplyResult(
        return_id=ret.id,
        status=ret.status,
        restocked_units=restocked,
        lines_skipped=skipped,
    )


@router.post("/returns/suggest-disposition", response_model=SuggestDispositionResponse)
async def suggest(
    payload: SuggestDispositionRequest,
) -> SuggestDispositionResponse:
    return SuggestDispositionResponse(
        disposition=suggest_disposition(payload.condition, payload.reason)
    )


@router.get("/returns/stats/summary", response_model=ReturnsStats)
async def stats(
    warehouse_id: UUID | None = None, db: AsyncSession = Depends(get_db)
) -> ReturnsStats:
    if warehouse_id is not None:
        await get_or_404(db, Warehouse, warehouse_id, "Warehouse")
    summary = await summarise_returns(db, warehouse_id)
    return ReturnsStats(**summary)
