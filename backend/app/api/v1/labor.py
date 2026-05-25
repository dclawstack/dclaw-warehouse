from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.labor import Shift, Worker
from app.models.warehouse import Warehouse
from app.schemas.labor import (
    ClockEvent,
    ForecastRead,
    ShiftCreate,
    ShiftRead,
    WorkerCreate,
    WorkerProductivityRead,
    WorkerRead,
    WorkerUpdate,
)
from app.services.labor import (
    DEFAULT_LOOKBACK_DAYS,
    DEFAULT_TARGET_PICKS_PER_WORKER_PER_DAY,
    compute_worker_productivity,
    forecast_demand,
)

router = APIRouter()


# ── Workers ───────────────────────────────────────────────────────────────
@router.post("/workers", response_model=WorkerRead, status_code=status.HTTP_201_CREATED)
async def create_worker(payload: WorkerCreate, db: AsyncSession = Depends(get_db)) -> Worker:
    obj = Worker(**payload.model_dump())
    db.add(obj)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Worker code already exists")
    await db.refresh(obj)
    return obj


@router.get("/workers", response_model=list[WorkerRead])
async def list_workers(
    active: bool | None = None, db: AsyncSession = Depends(get_db)
) -> list[Worker]:
    stmt = select(Worker).order_by(Worker.name)
    if active is not None:
        stmt = stmt.where(Worker.is_active.is_(active))
    return list((await db.execute(stmt)).scalars().all())


@router.get("/workers/{worker_id}", response_model=WorkerRead)
async def get_worker(worker_id: UUID, db: AsyncSession = Depends(get_db)) -> Worker:
    return await get_or_404(db, Worker, worker_id, "Worker")


@router.patch("/workers/{worker_id}", response_model=WorkerRead)
async def update_worker(
    worker_id: UUID, payload: WorkerUpdate, db: AsyncSession = Depends(get_db)
) -> Worker:
    obj = await get_or_404(db, Worker, worker_id, "Worker")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return obj


# ── Shifts ────────────────────────────────────────────────────────────────
@router.post("/shifts", response_model=ShiftRead, status_code=status.HTTP_201_CREATED)
async def create_shift(payload: ShiftCreate, db: AsyncSession = Depends(get_db)) -> Shift:
    await get_or_404(db, Worker, payload.worker_id, "Worker")
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    if payload.scheduled_end <= payload.scheduled_start:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "scheduled_end must be after scheduled_start"
        )
    obj = Shift(**payload.model_dump())
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/shifts", response_model=list[ShiftRead])
async def list_shifts(
    worker_id: UUID | None = None,
    warehouse_id: UUID | None = None,
    status_filter: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[Shift]:
    stmt = select(Shift).order_by(Shift.scheduled_start.desc())
    if worker_id is not None:
        stmt = stmt.where(Shift.worker_id == worker_id)
    if warehouse_id is not None:
        stmt = stmt.where(Shift.warehouse_id == warehouse_id)
    if status_filter is not None:
        stmt = stmt.where(Shift.status == status_filter)
    return list((await db.execute(stmt)).scalars().all())


@router.post("/shifts/{shift_id}/clock-in", response_model=ShiftRead)
async def clock_in(
    shift_id: UUID, payload: ClockEvent, db: AsyncSession = Depends(get_db)
) -> Shift:
    shift = await get_or_404(db, Shift, shift_id, "Shift")
    if shift.status not in ("scheduled", "active"):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot clock in to {shift.status}")
    shift.actual_start = payload.at or datetime.now(timezone.utc)
    shift.status = "active"
    await db.commit()
    await db.refresh(shift)
    return shift


@router.post("/shifts/{shift_id}/clock-out", response_model=ShiftRead)
async def clock_out(
    shift_id: UUID, payload: ClockEvent, db: AsyncSession = Depends(get_db)
) -> Shift:
    shift = await get_or_404(db, Shift, shift_id, "Shift")
    if shift.status != "active":
        raise HTTPException(status.HTTP_409_CONFLICT, "Shift is not active")
    shift.actual_end = payload.at or datetime.now(timezone.utc)
    shift.status = "complete"
    await db.commit()
    await db.refresh(shift)
    return shift


# ── Metrics ───────────────────────────────────────────────────────────────
@router.get("/labor/leaderboard", response_model=list[WorkerProductivityRead])
async def labor_leaderboard(
    days: int = 7, db: AsyncSession = Depends(get_db)
) -> list[WorkerProductivityRead]:
    if days < 1 or days > 90:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "days must be between 1 and 90")
    until = datetime.now(timezone.utc)
    since = until - timedelta(days=days)
    rows = await compute_worker_productivity(db, since=since, until=until)
    return [WorkerProductivityRead(**r.__dict__) for r in rows]


@router.get("/labor/forecast", response_model=ForecastRead)
async def labor_forecast(
    warehouse_id: UUID | None = None,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
    target_per_worker: int = DEFAULT_TARGET_PICKS_PER_WORKER_PER_DAY,
    db: AsyncSession = Depends(get_db),
) -> ForecastRead:
    if warehouse_id is not None:
        await get_or_404(db, Warehouse, warehouse_id, "Warehouse")
    result = await forecast_demand(
        db,
        warehouse_id=warehouse_id,
        lookback_days=lookback_days,
        target_per_worker=target_per_worker,
    )
    return ForecastRead(**result.__dict__)
