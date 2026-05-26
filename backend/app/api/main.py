from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import health
from app.api.v1 import (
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


@asynccontextmanager
async def lifespan(app: FastAPI):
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

app.include_router(health.router, prefix="/health", tags=["health"])
app.include_router(warehouses.router, prefix="/api/v1", tags=["warehouses"])
app.include_router(catalog.router, prefix="/api/v1", tags=["catalog"])
app.include_router(inventory.router, prefix="/api/v1", tags=["inventory"])
app.include_router(receiving.router, prefix="/api/v1", tags=["receiving"])
app.include_router(orders.router, prefix="/api/v1", tags=["orders"])
app.include_router(picking.router, prefix="/api/v1", tags=["picking"])
app.include_router(copilot.router, prefix="/api/v1", tags=["copilot"])
app.include_router(labor.router, prefix="/api/v1", tags=["labor"])
app.include_router(slotting.router, prefix="/api/v1", tags=["slotting"])
app.include_router(yard.router, prefix="/api/v1", tags=["yard"])
app.include_router(wcs.router, prefix="/api/v1", tags=["wcs"])
app.include_router(voice.router, prefix="/api/v1", tags=["voice"])
app.include_router(robotics.router, prefix="/api/v1", tags=["robotics"])
app.include_router(packaging.router, prefix="/api/v1", tags=["packaging"])
app.include_router(demo.router, prefix="/api/v1", tags=["demo"])
app.include_router(returns.router, prefix="/api/v1", tags=["returns"])
