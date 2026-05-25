from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import Timestamped


class ABCAnalyzeRequest(BaseModel):
    lookback_days: int = 30


class ABCResult(BaseModel):
    total_skus: int
    skus_classified: int
    a_count: int
    b_count: int
    c_count: int
    lookback_days: int


class ABCDistribution(BaseModel):
    a_count: int
    b_count: int
    c_count: int
    unclassified: int


class SlottingMoveRead(Timestamped):
    warehouse_id: UUID
    sku_id: UUID
    source_bin_id: UUID
    target_bin_id: UUID
    quantity: int
    status: str
    reason: str | None
    score: int
    applied_at: datetime | None
