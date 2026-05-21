from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Timestamped


class PickListLineCreate(BaseModel):
    sku_id: UUID
    quantity: int = Field(gt=0)
    bin_id: UUID | None = None
    order_line_id: UUID | None = None
    sequence: int = 0


class PickListLineRead(Timestamped):
    picklist_id: UUID
    order_line_id: UUID | None
    sku_id: UUID
    bin_id: UUID | None
    sequence: int
    quantity: int
    picked_quantity: int


class PickListCreate(BaseModel):
    reference: str = Field(min_length=1, max_length=64)
    warehouse_id: UUID
    order_id: UUID | None = None
    assigned_to: str | None = None
    strategy: str = Field(default="single", max_length=32)
    lines: list[PickListLineCreate] = Field(default_factory=list)


class PickListUpdate(BaseModel):
    status: str | None = None
    assigned_to: str | None = None


class PickListRead(Timestamped):
    reference: str
    warehouse_id: UUID
    order_id: UUID | None
    assigned_to: str | None
    status: str
    strategy: str
    lines: list[PickListLineRead]


class PickRecord(BaseModel):
    picklist_line_id: UUID
    picked_quantity: int = Field(ge=0)


class RouteStop(BaseModel):
    sequence: int
    line_id: UUID
    sku_id: UUID
    bin_id: UUID | None
    bin_code: str | None
    aisle: str | None
    rack: str | None
    shelf: str | None
    quantity: int


class PickRoute(BaseModel):
    picklist_id: UUID
    total_distance: int
    seed_distance: int
    distance_saved: int
    iterations: int
    stops: list[RouteStop]


class PickListFromOrder(BaseModel):
    reference: str = Field(min_length=1, max_length=64)
    assigned_to: str | None = None
    strategy: str = Field(default="single", max_length=32)


class UnfulfilledLine(BaseModel):
    order_line_id: UUID
    missing_quantity: int


class PickListFromOrderResponse(BaseModel):
    picklist: PickListRead
    route: PickRoute
    unfulfilled: list[UnfulfilledLine]
