from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.robotics import Robot, RobotTask
from app.models.warehouse import Bin, Warehouse
from app.schemas.robotics import (
    FleetSnapshot,
    RobotCreate,
    RobotRead,
    RobotTaskAck,
    RobotTaskCreate,
    RobotTaskRead,
    RobotTelemetry,
    RobotUpdate,
)
from app.services.robotics import complete_task, dispatch, record_telemetry

router = APIRouter()


# ── Robots ────────────────────────────────────────────────────────────────
@router.post("/robots", response_model=RobotRead, status_code=status.HTTP_201_CREATED)
async def create_robot(payload: RobotCreate, db: AsyncSession = Depends(get_db)) -> Robot:
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    obj = Robot(**payload.model_dump())
    db.add(obj)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Robot code already exists in this warehouse")
    await db.refresh(obj)
    return obj


@router.get("/robots", response_model=list[RobotRead])
async def list_robots(
    warehouse_id: UUID | None = None,
    status_filter: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[Robot]:
    stmt = select(Robot).order_by(Robot.code)
    if warehouse_id is not None:
        stmt = stmt.where(Robot.warehouse_id == warehouse_id)
    if status_filter is not None:
        stmt = stmt.where(Robot.status == status_filter)
    return list((await db.execute(stmt)).scalars().all())


@router.patch("/robots/{robot_id}", response_model=RobotRead)
async def update_robot(
    robot_id: UUID, payload: RobotUpdate, db: AsyncSession = Depends(get_db)
) -> Robot:
    obj = await get_or_404(db, Robot, robot_id, "Robot")
    data = payload.model_dump(exclude_unset=True)
    if "current_bin_id" in data and data["current_bin_id"] is not None:
        await get_or_404(db, Bin, data["current_bin_id"], "Bin")
    for k, v in data.items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.post("/robots/{robot_id}/telemetry", response_model=RobotRead)
async def post_telemetry(
    robot_id: UUID, payload: RobotTelemetry, db: AsyncSession = Depends(get_db)
) -> Robot:
    await get_or_404(db, Robot, robot_id, "Robot")
    if payload.current_bin_id is not None:
        await get_or_404(db, Bin, payload.current_bin_id, "Bin")
    robot = await record_telemetry(
        db,
        robot_id=robot_id,
        battery_pct=payload.battery_pct,
        status=payload.status,
        current_bin_id=payload.current_bin_id,
    )
    await db.commit()
    await db.refresh(robot)
    return robot


# ── Tasks ─────────────────────────────────────────────────────────────────
@router.post(
    "/robot-tasks", response_model=RobotTaskRead, status_code=status.HTTP_201_CREATED
)
async def create_task(
    payload: RobotTaskCreate, db: AsyncSession = Depends(get_db)
) -> RobotTask:
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    for label, bid in (
        ("Source bin", payload.source_bin_id),
        ("Destination bin", payload.destination_bin_id),
    ):
        if bid is not None:
            await get_or_404(db, Bin, bid, label)

    task = RobotTask(**payload.model_dump())
    db.add(task)
    await db.flush()
    await dispatch(db, task)
    await db.commit()
    await db.refresh(task)
    return task


@router.get("/robot-tasks", response_model=list[RobotTaskRead])
async def list_tasks(
    warehouse_id: UUID | None = None,
    status_filter: str | None = None,
    assigned_robot_id: UUID | None = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
) -> list[RobotTask]:
    stmt = (
        select(RobotTask)
        .order_by(RobotTask.created_at.desc())
        .limit(min(limit, 500))
    )
    if warehouse_id is not None:
        stmt = stmt.where(RobotTask.warehouse_id == warehouse_id)
    if status_filter is not None:
        stmt = stmt.where(RobotTask.status == status_filter)
    if assigned_robot_id is not None:
        stmt = stmt.where(RobotTask.assigned_robot_id == assigned_robot_id)
    return list((await db.execute(stmt)).scalars().all())


@router.post("/robot-tasks/{task_id}/ack", response_model=RobotTaskRead)
async def ack_task(
    task_id: UUID, payload: RobotTaskAck, db: AsyncSession = Depends(get_db)
) -> RobotTask:
    task = await get_or_404(db, RobotTask, task_id, "Robot task")
    if task.status not in ("dispatched", "in_progress"):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot ack from {task.status}")
    if payload.success:
        try:
            await complete_task(db, task)
        except ValueError as e:
            await db.rollback()
            raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    else:
        task.status = "failed"
        task.error = payload.error or "robot reported failure"
        if task.assigned_robot_id:
            robot = (
                await db.execute(select(Robot).where(Robot.id == task.assigned_robot_id))
            ).scalar_one()
            robot.status = "idle"
    await db.commit()
    await db.refresh(task)
    return task


# ── Fleet snapshot ────────────────────────────────────────────────────────
@router.get("/robotics/fleet", response_model=FleetSnapshot)
async def fleet_snapshot(
    warehouse_id: UUID | None = None, db: AsyncSession = Depends(get_db)
) -> FleetSnapshot:
    if warehouse_id is not None:
        await get_or_404(db, Warehouse, warehouse_id, "Warehouse")

    robots_q = select(Robot).order_by(Robot.code)
    if warehouse_id is not None:
        robots_q = robots_q.where(Robot.warehouse_id == warehouse_id)
    robots = list((await db.execute(robots_q)).scalars().all())

    by_status: dict[str, int] = {}
    for r in robots:
        by_status[r.status] = by_status.get(r.status, 0) + 1
    avg_battery = round(sum(r.battery_pct for r in robots) / len(robots), 1) if robots else 0.0

    queued_q = select(func.count(RobotTask.id)).where(RobotTask.status == "queued")
    in_flight_q = select(func.count(RobotTask.id)).where(
        RobotTask.status.in_(("dispatched", "in_progress"))
    )
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    completed_q = select(func.count(RobotTask.id)).where(
        RobotTask.status == "complete",
        RobotTask.completed_at >= today_start,
    )
    if warehouse_id is not None:
        queued_q = queued_q.where(RobotTask.warehouse_id == warehouse_id)
        in_flight_q = in_flight_q.where(RobotTask.warehouse_id == warehouse_id)
        completed_q = completed_q.where(RobotTask.warehouse_id == warehouse_id)

    queued = int((await db.execute(queued_q)).scalar_one())
    in_flight = int((await db.execute(in_flight_q)).scalar_one())
    completed_today = int((await db.execute(completed_q)).scalar_one())

    return FleetSnapshot(
        warehouse_id=warehouse_id,
        robots=[RobotRead.model_validate(r, from_attributes=True) for r in robots],
        by_status=by_status,
        avg_battery_pct=avg_battery,
        queued_tasks=queued,
        in_flight_tasks=in_flight,
        completed_today=completed_today,
    )
