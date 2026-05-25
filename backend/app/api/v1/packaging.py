from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.order import Order
from app.models.packaging import CartonType, PackageMeasurement
from app.models.warehouse import Warehouse
from app.schemas.packaging import (
    CartonSuggestionRead,
    CartonTypeCreate,
    CartonTypeRead,
    CartonTypeUpdate,
    MeasureRequest,
    OrderRequirements,
    PackageMeasurementRead,
    SuggestCartonResponse,
)
from app.services.packaging import billable_weight_g, dim_weight_g, suggest_cartons

router = APIRouter()


# ── Carton types ──────────────────────────────────────────────────────────
@router.post(
    "/carton-types", response_model=CartonTypeRead, status_code=status.HTTP_201_CREATED
)
async def create_carton(
    payload: CartonTypeCreate, db: AsyncSession = Depends(get_db)
) -> CartonType:
    obj = CartonType(**payload.model_dump())
    db.add(obj)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Carton code already exists")
    await db.refresh(obj)
    return obj


@router.get("/carton-types", response_model=list[CartonTypeRead])
async def list_cartons(
    active: bool | None = None, db: AsyncSession = Depends(get_db)
) -> list[CartonType]:
    stmt = select(CartonType).order_by(CartonType.code)
    if active is not None:
        stmt = stmt.where(CartonType.is_active.is_(active))
    return list((await db.execute(stmt)).scalars().all())


@router.patch("/carton-types/{carton_id}", response_model=CartonTypeRead)
async def update_carton(
    carton_id: UUID, payload: CartonTypeUpdate, db: AsyncSession = Depends(get_db)
) -> CartonType:
    obj = await get_or_404(db, CartonType, carton_id, "Carton type")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return obj


# ── Measurement ───────────────────────────────────────────────────────────
@router.post(
    "/packaging/measure",
    response_model=PackageMeasurementRead,
    status_code=status.HTTP_201_CREATED,
)
async def measure_package(
    payload: MeasureRequest, db: AsyncSession = Depends(get_db)
) -> PackageMeasurement:
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    if payload.order_id is not None:
        await get_or_404(db, Order, payload.order_id, "Order")
    if payload.carton_type_id is not None:
        await get_or_404(db, CartonType, payload.carton_type_id, "Carton type")

    dim = dim_weight_g(
        payload.length_cm, payload.width_cm, payload.height_cm, payload.divisor
    )
    billable = billable_weight_g(payload.actual_weight_g, dim)
    obj = PackageMeasurement(
        warehouse_id=payload.warehouse_id,
        order_id=payload.order_id,
        carton_type_id=payload.carton_type_id,
        length_cm=payload.length_cm,
        width_cm=payload.width_cm,
        height_cm=payload.height_cm,
        actual_weight_g=payload.actual_weight_g,
        divisor=payload.divisor,
        dim_weight_g=dim,
        billable_weight_g=billable,
        captured_by=payload.captured_by,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/packaging/measurements", response_model=list[PackageMeasurementRead])
async def list_measurements(
    order_id: UUID | None = None,
    warehouse_id: UUID | None = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
) -> list[PackageMeasurement]:
    stmt = (
        select(PackageMeasurement)
        .order_by(PackageMeasurement.created_at.desc())
        .limit(min(limit, 500))
    )
    if order_id is not None:
        stmt = stmt.where(PackageMeasurement.order_id == order_id)
    if warehouse_id is not None:
        stmt = stmt.where(PackageMeasurement.warehouse_id == warehouse_id)
    return list((await db.execute(stmt)).scalars().all())


# ── Suggester ─────────────────────────────────────────────────────────────
@router.post("/packaging/suggest-carton", response_model=SuggestCartonResponse)
async def suggest(
    order_id: UUID,
    divisor: int = 5000,
    limit: int = 5,
    db: AsyncSession = Depends(get_db),
) -> SuggestCartonResponse:
    order = await get_or_404(db, Order, order_id, "Order")
    if divisor <= 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "divisor must be positive")
    suggestions, req = await suggest_cartons(db, order, divisor=divisor, limit=limit)
    return SuggestCartonResponse(
        requirements=OrderRequirements(**req.__dict__),
        suggestions=[CartonSuggestionRead(**s.__dict__) for s in suggestions],
    )
