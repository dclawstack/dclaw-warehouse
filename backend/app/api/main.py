from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import health
from app.api.v1 import (
    auth,
    catalog,
    copilot,
    demo,
    inventory,
    labor,
    orders,
    packaging,
    picking,
    receiving,
    returns,
    robotics,
    slotting,
    voice,
    warehouses,
    wcs,
    yard,
)
from app.core.config import settings
from app.core.database import init_db
from app.services.auth import get_current_user


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create any missing tables on startup so a freshly-provisioned database
    # is usable without a separate migration step.
    await init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Public — no auth required.
app.include_router(health.router, prefix="/health", tags=["health"])
app.include_router(auth.router, prefix="/api/v1", tags=["auth"])
app.include_router(demo.router, prefix="/api/v1", tags=["demo"])

# Protected — every route gates on a valid bearer token.
_PROTECTED = [Depends(get_current_user)]
app.include_router(
    warehouses.router, prefix="/api/v1", tags=["warehouses"], dependencies=_PROTECTED
)
app.include_router(
    catalog.router, prefix="/api/v1", tags=["catalog"], dependencies=_PROTECTED
)
app.include_router(
    inventory.router, prefix="/api/v1", tags=["inventory"], dependencies=_PROTECTED
)
app.include_router(
    receiving.router, prefix="/api/v1", tags=["receiving"], dependencies=_PROTECTED
)
app.include_router(
    orders.router, prefix="/api/v1", tags=["orders"], dependencies=_PROTECTED
)
app.include_router(
    picking.router, prefix="/api/v1", tags=["picking"], dependencies=_PROTECTED
)
app.include_router(
    copilot.router, prefix="/api/v1", tags=["copilot"], dependencies=_PROTECTED
)
app.include_router(
    labor.router, prefix="/api/v1", tags=["labor"], dependencies=_PROTECTED
)
app.include_router(
    slotting.router, prefix="/api/v1", tags=["slotting"], dependencies=_PROTECTED
)
app.include_router(
    yard.router, prefix="/api/v1", tags=["yard"], dependencies=_PROTECTED
)
app.include_router(
    wcs.router, prefix="/api/v1", tags=["wcs"], dependencies=_PROTECTED
)
app.include_router(
    voice.router, prefix="/api/v1", tags=["voice"], dependencies=_PROTECTED
)
app.include_router(
    robotics.router, prefix="/api/v1", tags=["robotics"], dependencies=_PROTECTED
)
app.include_router(
    packaging.router, prefix="/api/v1", tags=["packaging"], dependencies=_PROTECTED
)
app.include_router(
    returns.router, prefix="/api/v1", tags=["returns"], dependencies=_PROTECTED
)
