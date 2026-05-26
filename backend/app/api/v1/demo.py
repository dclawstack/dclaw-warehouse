from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.services.demo import gather_status, reset_demo, seed_demo

router = APIRouter()


def _require_enabled() -> None:
    if not settings.enable_demo_mode:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Demo mode is disabled (set ENABLE_DEMO_MODE=true)",
        )


@router.get("/demo/status")
async def demo_status(db: AsyncSession = Depends(get_db)) -> dict:
    """Probe — returns enabled:false (200) when the flag is off so the
    landing page can hide the section quietly instead of erroring."""
    snap = await gather_status(db, enabled=settings.enable_demo_mode)
    return snap.__dict__


@router.post("/demo/seed")
async def demo_seed(db: AsyncSession = Depends(get_db)) -> dict:
    _require_enabled()
    snap = await seed_demo(db)
    return snap.__dict__


@router.delete("/demo/reset")
async def demo_reset(db: AsyncSession = Depends(get_db)) -> dict:
    _require_enabled()
    snap = await reset_demo(db)
    return snap.__dict__
