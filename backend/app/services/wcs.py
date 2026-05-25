"""WCS device dispatcher + sortation rule evaluator.

The dispatcher is a thin stub. Real driver implementations live behind the
`Driver` protocol — the default `LoggingDriver` just transitions the command
to `dispatched` so the rest of the system can observe progress. A swap-in
PLC / MQTT / OPC-UA driver should:
  1. Implement `dispatch(device, command)` to push the payload to hardware.
  2. Translate device-side acks/faults into POSTs to /api/v1/wcs/events,
     which closes the loop via `record_event`.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Protocol
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sku import SKU
from app.models.wcs import SortationRule, WCSCommand, WCSDevice, WCSEvent

logger = logging.getLogger(__name__)


class Driver(Protocol):
    async def dispatch(self, device: WCSDevice, command: WCSCommand) -> None: ...


class LoggingDriver:
    """Default driver — records the dispatch and trusts the device to ack."""

    async def dispatch(self, device: WCSDevice, command: WCSCommand) -> None:
        logger.info(
            "wcs.dispatch device=%s code=%s kind=%s payload=%s",
            device.id,
            device.code,
            command.kind,
            command.payload,
        )


_driver: Driver = LoggingDriver()


def set_driver(driver: Driver) -> None:
    """Swap the active driver (used in tests and by real integrations)."""
    global _driver
    _driver = driver


async def dispatch_command(db: AsyncSession, command: WCSCommand) -> WCSCommand:
    device = (
        await db.execute(select(WCSDevice).where(WCSDevice.id == command.device_id))
    ).scalar_one()
    if device.status not in ("online", "maintenance"):
        command.status = "failed"
        command.error = f"device is {device.status}"
        return command
    try:
        await _driver.dispatch(device, command)
    except Exception as e:
        command.status = "failed"
        command.error = str(e)[:500]
        return command
    command.status = "dispatched"
    command.dispatched_at = datetime.now(timezone.utc)
    return command


async def record_event(
    db: AsyncSession,
    *,
    device_id: UUID,
    kind: str,
    payload: dict,
    occurred_at: datetime | None = None,
) -> WCSEvent:
    event = WCSEvent(
        device_id=device_id,
        kind=kind,
        payload=payload or {},
        occurred_at=occurred_at or datetime.now(timezone.utc),
    )
    db.add(event)

    # Status changes flowing back update the device record.
    if kind == "status_change":
        new_status = payload.get("status") if isinstance(payload, dict) else None
        if new_status:
            device = (
                await db.execute(select(WCSDevice).where(WCSDevice.id == device_id))
            ).scalar_one_or_none()
            if device is not None:
                device.status = new_status
    return event


async def resolve_sort_lane(
    db: AsyncSession, device_id: UUID, sku_id: UUID
) -> int | None:
    """Pick the highest-priority lane rule matching this SKU.

    Match order:
      1. Exact sku_id match (highest priority + most recent)
      2. sku_code_pattern LIKE match
    Returns None if nothing matches.
    """
    sku = (await db.execute(select(SKU).where(SKU.id == sku_id))).scalar_one_or_none()
    if sku is None:
        return None
    rules_stmt = (
        select(SortationRule)
        .where(
            SortationRule.device_id == device_id,
            or_(
                SortationRule.sku_id == sku_id,
                SortationRule.sku_code_pattern.is_not(None),
            ),
        )
        .order_by(
            SortationRule.sku_id.is_(None),  # exact match wins ties
            SortationRule.priority.desc(),
            SortationRule.created_at.asc(),
        )
    )
    candidates = list((await db.execute(rules_stmt)).scalars().all())
    for r in candidates:
        if r.sku_id == sku_id:
            return r.lane
        if r.sku_code_pattern and _like_match(sku.code, r.sku_code_pattern):
            return r.lane
    return None


def _like_match(value: str, pattern: str) -> bool:
    """Cheap SQL-LIKE evaluation: `%` matches anything, `_` matches one char."""
    import re

    regex = "^" + re.escape(pattern).replace("%", ".*").replace("_", ".") + "$"
    return re.match(regex, value) is not None
