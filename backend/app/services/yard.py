"""Dock auto-assignment + appointment workflow.

When a trailer is checked in, find an available dock door that matches the
appointment's kind (inbound/outbound, or `any`). Among candidates, pick the
lowest-numbered free door — that keeps the floor predictable for yard staff.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.yard import DockDoor, YardAppointment


async def find_available_dock(
    db: AsyncSession, warehouse_id: UUID, appointment_kind: str
) -> DockDoor | None:
    stmt = (
        select(DockDoor)
        .where(
            DockDoor.warehouse_id == warehouse_id,
            DockDoor.status == "available",
            DockDoor.kind.in_((appointment_kind, "any")),
        )
        .order_by(DockDoor.number)
    )
    return (await db.execute(stmt)).scalars().first()


def _natural_dock_number(value: str) -> tuple[int, str]:
    """Sort key so 'D-2' beats 'D-10' when both are digits with the same prefix."""
    digits = "".join(c for c in value if c.isdigit())
    return (int(digits) if digits else 0, value)


async def auto_assign_dock(
    db: AsyncSession, appointment: YardAppointment
) -> DockDoor | None:
    """Assign the first matching available dock to an appointment.

    Caller must commit. Returns the assigned dock (or None if none available)."""
    if appointment.status not in ("checked_in", "scheduled"):
        return appointment.dock_door
    if appointment.dock_door_id is not None:
        return appointment.dock_door

    candidates = (
        await db.execute(
            select(DockDoor)
            .where(
                DockDoor.warehouse_id == appointment.warehouse_id,
                DockDoor.status == "available",
                DockDoor.kind.in_((appointment.kind, "any")),
            )
        )
    ).scalars().all()
    if not candidates:
        return None
    candidates.sort(key=lambda d: _natural_dock_number(d.number))
    chosen = candidates[0]
    appointment.dock_door_id = chosen.id
    appointment.status = "at_dock"
    appointment.docked_at = datetime.now(timezone.utc)
    chosen.status = "occupied"
    return chosen
