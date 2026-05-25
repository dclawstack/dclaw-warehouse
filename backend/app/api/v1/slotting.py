from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.sku import SKU
from app.models.slotting import SlottingMove
from app.models.warehouse import Warehouse
from app.schemas.slotting import (
    ABCAnalyzeRequest,
    ABCDistribution,
    ABCResult,
    SlottingMoveRead,
)
from app.services.slotting import analyze_abc as _analyze_abc
from app.services.slotting import apply_move, refresh_suggestions

router = APIRouter()


@router.post("/slotting/analyze", response_model=ABCResult)
async def analyze_abc_endpoint(
    payload: ABCAnalyzeRequest, db: AsyncSession = Depends(get_db)
) -> ABCResult:
    if payload.lookback_days < 1 or payload.lookback_days > 365:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "lookback_days must be between 1 and 365"
        )
    result = await _analyze_abc(db, lookback_days=payload.lookback_days)
    return ABCResult(**result.__dict__)


@router.get("/slotting/distribution", response_model=ABCDistribution)
async def abc_distribution(db: AsyncSession = Depends(get_db)) -> ABCDistribution:
    rows = (
        await db.execute(
            select(SKU.velocity_class, func.count(SKU.id)).group_by(SKU.velocity_class)
        )
    ).all()
    counts = {cls: int(c) for cls, c in rows}
    return ABCDistribution(
        a_count=counts.get("A", 0),
        b_count=counts.get("B", 0),
        c_count=counts.get("C", 0),
        unclassified=counts.get(None, 0),
    )


@router.post(
    "/slotting/suggest",
    response_model=list[SlottingMoveRead],
    status_code=status.HTTP_201_CREATED,
)
async def suggest(
    warehouse_id: UUID,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
) -> list[SlottingMove]:
    await get_or_404(db, Warehouse, warehouse_id, "Warehouse")
    return await refresh_suggestions(db, warehouse_id, limit=limit)


@router.get("/slotting/moves", response_model=list[SlottingMoveRead])
async def list_moves(
    warehouse_id: UUID | None = None,
    status_filter: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[SlottingMove]:
    stmt = select(SlottingMove).order_by(SlottingMove.score.desc(), SlottingMove.created_at.desc())
    if warehouse_id is not None:
        stmt = stmt.where(SlottingMove.warehouse_id == warehouse_id)
    if status_filter is not None:
        stmt = stmt.where(SlottingMove.status == status_filter)
    return list((await db.execute(stmt)).scalars().all())


@router.post("/slotting/moves/{move_id}/apply", response_model=SlottingMoveRead)
async def apply_move_endpoint(
    move_id: UUID, db: AsyncSession = Depends(get_db)
) -> SlottingMove:
    move = await get_or_404(db, SlottingMove, move_id, "Slotting move")
    if move.status not in ("suggested", "accepted"):
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Cannot apply move with status {move.status}"
        )
    try:
        await apply_move(db, move)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    await db.commit()
    await db.refresh(move)
    return move


@router.post("/slotting/moves/{move_id}/dismiss", response_model=SlottingMoveRead)
async def dismiss_move(
    move_id: UUID, db: AsyncSession = Depends(get_db)
) -> SlottingMove:
    move = await get_or_404(db, SlottingMove, move_id, "Slotting move")
    if move.status not in ("suggested", "accepted"):
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Cannot dismiss move with status {move.status}"
        )
    move.status = "dismissed"
    await db.commit()
    await db.refresh(move)
    return move
