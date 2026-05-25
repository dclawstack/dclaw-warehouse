from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.warehouse import Warehouse
from app.models.yard import DockDoor, Trailer, YardAppointment
from app.schemas.yard import (
    AppointmentCreate,
    AppointmentRead,
    AppointmentUpdate,
    AssignDockRequest,
    DockDoorCreate,
    DockDoorRead,
    DockDoorUpdate,
    TrailerCreate,
    TrailerRead,
    YardSnapshot,
)
from app.services.yard import auto_assign_dock

router = APIRouter()


# ── Dock doors ────────────────────────────────────────────────────────────
@router.post("/dock-doors", response_model=DockDoorRead, status_code=status.HTTP_201_CREATED)
async def create_dock(payload: DockDoorCreate, db: AsyncSession = Depends(get_db)) -> DockDoor:
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    obj = DockDoor(**payload.model_dump())
    db.add(obj)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Dock door number already exists in this warehouse")
    await db.refresh(obj)
    return obj


@router.get("/dock-doors", response_model=list[DockDoorRead])
async def list_docks(
    warehouse_id: UUID | None = None, db: AsyncSession = Depends(get_db)
) -> list[DockDoor]:
    stmt = select(DockDoor).order_by(DockDoor.number)
    if warehouse_id is not None:
        stmt = stmt.where(DockDoor.warehouse_id == warehouse_id)
    return list((await db.execute(stmt)).scalars().all())


@router.patch("/dock-doors/{dock_id}", response_model=DockDoorRead)
async def update_dock(
    dock_id: UUID, payload: DockDoorUpdate, db: AsyncSession = Depends(get_db)
) -> DockDoor:
    obj = await get_or_404(db, DockDoor, dock_id, "Dock door")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return obj


# ── Trailers ──────────────────────────────────────────────────────────────
@router.post("/trailers", response_model=TrailerRead, status_code=status.HTTP_201_CREATED)
async def create_trailer(payload: TrailerCreate, db: AsyncSession = Depends(get_db)) -> Trailer:
    obj = Trailer(**payload.model_dump())
    db.add(obj)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "License plate already exists")
    await db.refresh(obj)
    return obj


@router.get("/trailers", response_model=list[TrailerRead])
async def list_trailers(db: AsyncSession = Depends(get_db)) -> list[Trailer]:
    return list((await db.execute(select(Trailer).order_by(Trailer.license_plate))).scalars().all())


# ── Appointments ──────────────────────────────────────────────────────────
@router.post(
    "/appointments",
    response_model=AppointmentRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_appointment(
    payload: AppointmentCreate, db: AsyncSession = Depends(get_db)
) -> YardAppointment:
    await get_or_404(db, Trailer, payload.trailer_id, "Trailer")
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    obj = YardAppointment(**payload.model_dump())
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/appointments", response_model=list[AppointmentRead])
async def list_appointments(
    warehouse_id: UUID | None = None,
    status_filter: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[YardAppointment]:
    stmt = select(YardAppointment).order_by(YardAppointment.scheduled_at)
    if warehouse_id is not None:
        stmt = stmt.where(YardAppointment.warehouse_id == warehouse_id)
    if status_filter is not None:
        stmt = stmt.where(YardAppointment.status == status_filter)
    return list((await db.execute(stmt)).scalars().all())


@router.patch("/appointments/{appt_id}", response_model=AppointmentRead)
async def update_appointment(
    appt_id: UUID, payload: AppointmentUpdate, db: AsyncSession = Depends(get_db)
) -> YardAppointment:
    obj = await get_or_404(db, YardAppointment, appt_id, "Appointment")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.post("/appointments/{appt_id}/check-in", response_model=AppointmentRead)
async def check_in(appt_id: UUID, db: AsyncSession = Depends(get_db)) -> YardAppointment:
    appt = await get_or_404(db, YardAppointment, appt_id, "Appointment")
    if appt.status != "scheduled":
        raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot check in from {appt.status}")
    appt.status = "checked_in"
    appt.checked_in_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(appt)
    return appt


@router.post("/appointments/{appt_id}/assign-dock", response_model=AppointmentRead)
async def assign_dock(
    appt_id: UUID,
    payload: AssignDockRequest,
    db: AsyncSession = Depends(get_db),
) -> YardAppointment:
    appt = await get_or_404(db, YardAppointment, appt_id, "Appointment")
    if appt.status not in ("scheduled", "checked_in"):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot dock from {appt.status}")
    if appt.dock_door_id is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Appointment already at a dock")

    if payload.dock_door_id is not None:
        dock = await get_or_404(db, DockDoor, payload.dock_door_id, "Dock door")
        if dock.warehouse_id != appt.warehouse_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Dock is at a different warehouse")
        if dock.status != "available":
            raise HTTPException(status.HTTP_409_CONFLICT, f"Dock is {dock.status}")
        if dock.kind not in (appt.kind, "any"):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Dock kind {dock.kind} does not match appointment kind {appt.kind}",
            )
        appt.dock_door_id = dock.id
        appt.status = "at_dock"
        appt.docked_at = datetime.now(timezone.utc)
        dock.status = "occupied"
    else:
        chosen = await auto_assign_dock(db, appt)
        if chosen is None:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "No available dock matching this appointment"
            )

    await db.commit()
    await db.refresh(appt)
    return appt


@router.post("/appointments/{appt_id}/depart", response_model=AppointmentRead)
async def depart(appt_id: UUID, db: AsyncSession = Depends(get_db)) -> YardAppointment:
    appt = await get_or_404(db, YardAppointment, appt_id, "Appointment")
    if appt.status not in ("at_dock", "checked_in"):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot depart from {appt.status}")
    if appt.dock_door_id is not None:
        dock = await get_or_404(db, DockDoor, appt.dock_door_id, "Dock door")
        dock.status = "available"
    appt.status = "departed"
    appt.departed_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(appt)
    return appt


# ── Snapshot ──────────────────────────────────────────────────────────────
@router.get("/yard/status", response_model=YardSnapshot)
async def yard_status(
    warehouse_id: UUID | None = None, db: AsyncSession = Depends(get_db)
) -> YardSnapshot:
    if warehouse_id is not None:
        await get_or_404(db, Warehouse, warehouse_id, "Warehouse")

    docks_q = select(DockDoor)
    if warehouse_id is not None:
        docks_q = docks_q.where(DockDoor.warehouse_id == warehouse_id)
    docks = list((await db.execute(docks_q.order_by(DockDoor.number))).scalars().all())

    now = datetime.now(timezone.utc)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)

    appts_q = (
        select(YardAppointment)
        .where(YardAppointment.scheduled_at >= day_start, YardAppointment.scheduled_at < day_end)
        .order_by(YardAppointment.scheduled_at)
    )
    if warehouse_id is not None:
        appts_q = appts_q.where(YardAppointment.warehouse_id == warehouse_id)
    appts_today = list((await db.execute(appts_q)).scalars().all())

    in_yard_q = select(YardAppointment).where(
        YardAppointment.status.in_(("checked_in", "at_dock"))
    )
    if warehouse_id is not None:
        in_yard_q = in_yard_q.where(YardAppointment.warehouse_id == warehouse_id)
    in_yard = list((await db.execute(in_yard_q)).scalars().all())

    return YardSnapshot(
        warehouse_id=warehouse_id,
        dock_doors=[DockDoorRead.model_validate(d, from_attributes=True) for d in docks],
        docks_available=sum(1 for d in docks if d.status == "available"),
        docks_occupied=sum(1 for d in docks if d.status == "occupied"),
        trailers_in_yard=len(in_yard),
        upcoming_today=sum(1 for a in appts_today if a.status in ("scheduled", "checked_in")),
        appointments_today=[
            AppointmentRead.model_validate(a, from_attributes=True) for a in appts_today
        ],
    )
