"""Labor metrics + simple demand forecast.

Productivity is computed by aggregating completed PickLists and PutawayTasks
keyed by `assigned_to` (which holds the worker code). Shift hours come from
shifts whose actual_start / actual_end are set.

The forecast is a 7-day moving average of completed pick units — boring and
adequate for an operations dashboard. Anything fancier wants real seasonality.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.labor import Shift, Worker
from app.models.picking import PickList, PickListLine
from app.models.receiving import PutawayTask

DEFAULT_LOOKBACK_DAYS = 14
DEFAULT_TARGET_PICKS_PER_WORKER_PER_DAY = 150


@dataclass
class WorkerProductivity:
    worker_id: UUID
    code: str
    name: str
    role: str
    picks_completed: int
    units_picked: int
    putaway_completed: int
    units_put_away: int
    shift_hours: float
    units_per_hour: float


@dataclass
class ForecastResult:
    lookback_days: int
    days_with_data: int
    avg_daily_units: float
    forecast_next_day_units: float
    target_picks_per_worker_per_day: int
    required_workers: int
    scheduled_workers_today: int
    capacity_gap: int


async def compute_worker_productivity(
    db: AsyncSession, *, since: datetime, until: datetime
) -> list[WorkerProductivity]:
    workers = (await db.execute(select(Worker).where(Worker.is_active.is_(True)))).scalars().all()

    pick_rows = (
        await db.execute(
            select(
                PickList.assigned_to,
                func.count(PickListLine.id),
                func.coalesce(func.sum(PickListLine.picked_quantity), 0),
            )
            .select_from(PickList)
            .join(PickListLine, PickListLine.picklist_id == PickList.id)
            .where(
                PickList.status == "complete",
                PickList.updated_at.between(since, until),
                PickList.assigned_to.isnot(None),
            )
            .group_by(PickList.assigned_to)
        )
    ).all()
    picks_by_code = {code: (int(c), int(q)) for code, c, q in pick_rows}

    putaway_rows = (
        await db.execute(
            select(
                PutawayTask.assigned_to,
                func.count(PutawayTask.id),
                func.coalesce(func.sum(PutawayTask.quantity), 0),
            )
            .where(
                PutawayTask.status == "complete",
                PutawayTask.updated_at.between(since, until),
                PutawayTask.assigned_to.isnot(None),
            )
            .group_by(PutawayTask.assigned_to)
        )
    ).all()
    putaway_by_code = {code: (int(c), int(q)) for code, c, q in putaway_rows}

    seconds = func.extract("epoch", Shift.actual_end - Shift.actual_start)
    shift_rows = (
        await db.execute(
            select(Shift.worker_id, func.coalesce(func.sum(seconds), 0))
            .where(
                Shift.status == "complete",
                Shift.actual_start.isnot(None),
                Shift.actual_end.isnot(None),
                Shift.actual_start >= since,
                Shift.actual_end <= until,
            )
            .group_by(Shift.worker_id)
        )
    ).all()
    hours_by_worker = {wid: float(s) / 3600.0 for wid, s in shift_rows}

    out: list[WorkerProductivity] = []
    for w in workers:
        picks_c, picks_q = picks_by_code.get(w.code, (0, 0))
        put_c, put_q = putaway_by_code.get(w.code, (0, 0))
        hours = hours_by_worker.get(w.id, 0.0)
        upu = (picks_q + put_q) / hours if hours > 0 else 0.0
        out.append(
            WorkerProductivity(
                worker_id=w.id,
                code=w.code,
                name=w.name,
                role=w.role,
                picks_completed=picks_c,
                units_picked=picks_q,
                putaway_completed=put_c,
                units_put_away=put_q,
                shift_hours=round(hours, 2),
                units_per_hour=round(upu, 2),
            )
        )
    out.sort(key=lambda p: -p.units_per_hour)
    return out


async def forecast_demand(
    db: AsyncSession,
    *,
    warehouse_id: UUID | None = None,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
    target_per_worker: int = DEFAULT_TARGET_PICKS_PER_WORKER_PER_DAY,
    now: datetime | None = None,
) -> ForecastResult:
    now = now or datetime.now(timezone.utc)
    window_start = now - timedelta(days=lookback_days)

    day_bucket = func.date_trunc("day", PickList.updated_at)
    stmt = (
        select(day_bucket, func.coalesce(func.sum(PickListLine.picked_quantity), 0))
        .select_from(PickList)
        .join(PickListLine, PickListLine.picklist_id == PickList.id)
        .where(
            PickList.status == "complete",
            PickList.updated_at >= window_start,
        )
        .group_by(day_bucket)
    )
    if warehouse_id is not None:
        stmt = stmt.where(PickList.warehouse_id == warehouse_id)
    rows = (await db.execute(stmt)).all()

    daily_totals = [int(q) for _, q in rows]
    days_with_data = len(daily_totals)
    avg = sum(daily_totals) / days_with_data if days_with_data else 0.0

    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = today_start + timedelta(days=1)
    shift_stmt = select(func.count(Shift.id)).where(
        Shift.status.in_(("scheduled", "active")),
        Shift.scheduled_start < today_end,
        Shift.scheduled_end > today_start,
    )
    if warehouse_id is not None:
        shift_stmt = shift_stmt.where(Shift.warehouse_id == warehouse_id)
    scheduled_today = int((await db.execute(shift_stmt)).scalar_one())

    forecast = avg
    required = int(forecast // target_per_worker) + (1 if forecast % target_per_worker else 0)
    return ForecastResult(
        lookback_days=lookback_days,
        days_with_data=days_with_data,
        avg_daily_units=round(avg, 2),
        forecast_next_day_units=round(forecast, 2),
        target_picks_per_worker_per_day=target_per_worker,
        required_workers=required,
        scheduled_workers_today=scheduled_today,
        capacity_gap=required - scheduled_today,
    )
