"""Robot fleet allocator + telemetry handler.

Allocation scoring (higher = better candidate):
  +50  required_kind match (or none required)
  +30  battery_pct ≥ 30 (else -50; running flat under task = bad)
  +20  status == idle
  -100 status in (charging, fault, offline)
  + closeness bonus: shared aisle with task.source_bin → +15
                     same warehouse only → +5

Inventory side-effects on task completion:
  move  : source → destination (lot=None tier)
  pick  : source → off-system (decrement only; whoever consumes ack)
  putaway: from off-system → destination (increment only)
  charge: no inventory change; toggles robot status to "charging"
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory import InventoryLevel
from app.models.robotics import Robot, RobotTask
from app.models.warehouse import Bin

LOW_BATTERY_THRESHOLD = 30


def _aisle_num(aisle: str | None) -> int:
    if not aisle:
        return 0
    nums = re.findall(r"\d+", aisle)
    if nums:
        return int(nums[-1])
    return ord(aisle[0].upper()) - ord("A") + 1


@dataclass
class _RankedRobot:
    robot: Robot
    score: int


async def _bin_aisle(db: AsyncSession, bin_id: UUID | None) -> int | None:
    if bin_id is None:
        return None
    bin_ = (await db.execute(select(Bin).where(Bin.id == bin_id))).scalar_one_or_none()
    return _aisle_num(bin_.aisle) if bin_ else None


async def allocate_robot(db: AsyncSession, task: RobotTask) -> Robot | None:
    candidates = (
        await db.execute(
            select(Robot).where(Robot.warehouse_id == task.warehouse_id)
        )
    ).scalars().all()
    if not candidates:
        return None

    task_aisle = await _bin_aisle(db, task.source_bin_id or task.destination_bin_id)

    ranked: list[_RankedRobot] = []
    for r in candidates:
        score = 5  # base for being in the right warehouse
        if task.required_kind is None or r.kind == task.required_kind:
            score += 50
        else:
            score -= 100
        if r.status == "idle":
            score += 20
        elif r.status in ("charging", "fault", "offline"):
            score -= 100
        if r.battery_pct >= LOW_BATTERY_THRESHOLD:
            score += 30
        else:
            score -= 50
        if task_aisle is not None and r.current_bin_id is not None:
            robot_aisle = await _bin_aisle(db, r.current_bin_id)
            if robot_aisle is not None and robot_aisle == task_aisle:
                score += 15
        ranked.append(_RankedRobot(robot=r, score=score))

    ranked.sort(key=lambda x: -x.score)
    best = ranked[0]
    # Require a positive net score — if everything is faulted/wrong kind, fail.
    if best.score <= 0:
        return None
    return best.robot


async def dispatch(db: AsyncSession, task: RobotTask) -> Robot | None:
    robot = await allocate_robot(db, task)
    if robot is None:
        task.status = "failed"
        task.error = "no eligible robot"
        return None
    task.assigned_robot_id = robot.id
    task.status = "dispatched"
    task.dispatched_at = datetime.now(timezone.utc)
    robot.status = "busy"
    return robot


async def complete_task(db: AsyncSession, task: RobotTask) -> None:
    """Apply inventory side-effects and free the robot. Caller must commit."""
    if task.kind == "move" and task.source_bin_id and task.destination_bin_id and task.sku_id:
        await _transfer_inventory(
            db, task.sku_id, task.source_bin_id, task.destination_bin_id, task.quantity
        )
    elif task.kind == "pick" and task.source_bin_id and task.sku_id and task.quantity > 0:
        await _decrement_inventory(db, task.sku_id, task.source_bin_id, task.quantity)
    elif task.kind == "putaway" and task.destination_bin_id and task.sku_id and task.quantity > 0:
        await _increment_inventory(db, task.sku_id, task.destination_bin_id, task.quantity)

    task.status = "complete"
    task.completed_at = datetime.now(timezone.utc)

    if task.assigned_robot_id:
        robot = (
            await db.execute(select(Robot).where(Robot.id == task.assigned_robot_id))
        ).scalar_one()
        if task.kind == "charge":
            robot.status = "charging"
        else:
            robot.status = "idle"
        if task.destination_bin_id:
            robot.current_bin_id = task.destination_bin_id


async def _transfer_inventory(
    db: AsyncSession, sku_id: UUID, src: UUID, dst: UUID, qty: int
) -> None:
    await _decrement_inventory(db, sku_id, src, qty)
    await _increment_inventory(db, sku_id, dst, qty)


async def _decrement_inventory(db: AsyncSession, sku_id: UUID, bin_id: UUID, qty: int) -> None:
    level = (
        await db.execute(
            select(InventoryLevel).where(
                InventoryLevel.sku_id == sku_id,
                InventoryLevel.bin_id == bin_id,
                InventoryLevel.lot_id.is_(None),
            )
        )
    ).scalar_one_or_none()
    if level is None or level.quantity < qty:
        raise ValueError(
            f"Source bin {bin_id} does not hold {qty} units of sku {sku_id}"
        )
    level.quantity -= qty


async def _increment_inventory(db: AsyncSession, sku_id: UUID, bin_id: UUID, qty: int) -> None:
    level = (
        await db.execute(
            select(InventoryLevel).where(
                InventoryLevel.sku_id == sku_id,
                InventoryLevel.bin_id == bin_id,
                InventoryLevel.lot_id.is_(None),
            )
        )
    ).scalar_one_or_none()
    if level is None:
        level = InventoryLevel(sku_id=sku_id, bin_id=bin_id, quantity=qty)
        db.add(level)
    else:
        level.quantity += qty


async def record_telemetry(
    db: AsyncSession,
    *,
    robot_id: UUID,
    battery_pct: int | None,
    status: str | None,
    current_bin_id: UUID | None,
) -> Robot:
    robot = (
        await db.execute(select(Robot).where(Robot.id == robot_id))
    ).scalar_one()
    if battery_pct is not None:
        robot.battery_pct = max(0, min(100, battery_pct))
    if status is not None:
        robot.status = status
    if current_bin_id is not None:
        robot.current_bin_id = current_bin_id
    robot.last_seen_at = datetime.now(timezone.utc)
    return robot
