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
    PickListFromOrder,
    PickListFromOrderResponse,
    PickListRead,
    PickListUpdate,
    PickRecord,
    PickRoute,
    RouteStop,
    UnfulfilledLine,
)
from app.services.picklist_builder import allocate_from_order
from app.services.route_optimizer import BinNode, optimize_bins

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


async def _bins_for_picklist(db: AsyncSession, picklist: PickList) -> dict[UUID, Bin | None]:
    bin_ids = {l.bin_id for l in picklist.lines if l.bin_id is not None}
    if not bin_ids:
        return {l.id: None for l in picklist.lines}
    rows = (await db.execute(select(Bin).where(Bin.id.in_(bin_ids)))).scalars().all()
    by_id = {b.id: b for b in rows}
    return {l.id: by_id.get(l.bin_id) if l.bin_id else None for l in picklist.lines}


def _route_from_picklist(picklist: PickList, bin_by_line: dict[UUID, Bin | None]) -> PickRoute:
    lines_with_bins = [(l, bin_by_line[l.id]) for l in picklist.lines if bin_by_line[l.id]]
    if not lines_with_bins:
        return PickRoute(
            picklist_id=picklist.id,
            total_distance=0,
            seed_distance=0,
            distance_saved=0,
            iterations=0,
            stops=[],
        )
    nodes = [BinNode.from_model(b) for _, b in lines_with_bins]
    route = optimize_bins(nodes)
    bin_to_line = {b.id: l for l, b in lines_with_bins}
    stops: list[RouteStop] = []
    for seq, bin_id in enumerate(route.ordered_bin_ids):
        line = bin_to_line[bin_id]
        bin_ = bin_by_line[line.id]
        stops.append(
            RouteStop(
                sequence=seq,
                line_id=line.id,
                sku_id=line.sku_id,
                bin_id=line.bin_id,
                bin_code=bin_.code if bin_ else None,
                aisle=bin_.aisle if bin_ else None,
                rack=bin_.rack if bin_ else None,
                shelf=bin_.shelf if bin_ else None,
                quantity=line.quantity,
            )
        )
    return PickRoute(
        picklist_id=picklist.id,
        total_distance=route.total_distance,
        seed_distance=route.seed_distance,
        distance_saved=route.savings,
        iterations=route.iterations,
        stops=stops,
    )


@router.get("/picklists/{picklist_id}/route", response_model=PickRoute)
async def picklist_route(picklist_id: UUID, db: AsyncSession = Depends(get_db)) -> PickRoute:
    picklist = await _load_picklist(db, picklist_id)
    bin_by_line = await _bins_for_picklist(db, picklist)
    return _route_from_picklist(picklist, bin_by_line)


@router.post("/picklists/{picklist_id}/optimize", response_model=PickRoute)
async def optimize_picklist(picklist_id: UUID, db: AsyncSession = Depends(get_db)) -> PickRoute:
    picklist = await _load_picklist(db, picklist_id)
    bin_by_line = await _bins_for_picklist(db, picklist)
    route = _route_from_picklist(picklist, bin_by_line)
    line_to_sequence = {stop.line_id: stop.sequence for stop in route.stops}
    for line in picklist.lines:
        if line.id in line_to_sequence:
            line.sequence = line_to_sequence[line.id]
    await db.commit()
    return route


@router.post(
    "/picklists/from-order/{order_id}",
    response_model=PickListFromOrderResponse,
    status_code=status.HTTP_201_CREATED,
)
async def picklist_from_order(
    order_id: UUID,
    payload: PickListFromOrder,
    db: AsyncSession = Depends(get_db),
) -> PickListFromOrderResponse:
    stmt = select(Order).where(Order.id == order_id).options(selectinload(Order.lines))
    order = (await db.execute(stmt)).scalar_one_or_none()
    if order is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found")

    allocation = await allocate_from_order(db, order)
    if not allocation.stops:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "No inventory available to allocate for this order",
        )

    picklist = PickList(
        reference=payload.reference,
        warehouse_id=order.warehouse_id,
        order_id=order.id,
        assigned_to=payload.assigned_to,
        strategy=payload.strategy,
    )
    for stop in allocation.stops:
        picklist.lines.append(
            PickListLine(
                sku_id=stop.sku_id,
                bin_id=stop.bin_id,
                order_line_id=stop.order_line_id,
                quantity=stop.quantity,
            )
        )
    db.add(picklist)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "PickList reference already exists")

    picklist = await _load_picklist(db, picklist.id)
    bin_by_line = await _bins_for_picklist(db, picklist)
    route = _route_from_picklist(picklist, bin_by_line)
    line_to_sequence = {stop.line_id: stop.sequence for stop in route.stops}
    for line in picklist.lines:
        if line.id in line_to_sequence:
            line.sequence = line_to_sequence[line.id]
    await db.commit()
    picklist = await _load_picklist(db, picklist.id)

    return PickListFromOrderResponse(
        picklist=PickListRead.model_validate(picklist),
        route=route,
        unfulfilled=[
            UnfulfilledLine(order_line_id=lid, missing_quantity=q)
            for lid, q in allocation.unfulfilled
        ],
    )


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
