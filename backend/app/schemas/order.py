from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Timestamped


class OrderLineCreate(BaseModel):
    sku_id: UUID
    quantity_ordered: int = Field(gt=0)


class OrderLineRead(Timestamped):
    order_id: UUID
    sku_id: UUID
    quantity_ordered: int
    quantity_picked: int


class OrderCreate(BaseModel):
    order_number: str = Field(min_length=1, max_length=64)
    warehouse_id: UUID
    customer_name: str = Field(min_length=1, max_length=255)
    customer_address: str | None = None
    priority: int = 0
    lines: list[OrderLineCreate] = Field(default_factory=list)


class OrderUpdate(BaseModel):
    status: str | None = None
    priority: int | None = None
    customer_address: str | None = None


class OrderRead(Timestamped):
    order_number: str
    warehouse_id: UUID
    customer_name: str
    customer_address: str | None
    status: str
    priority: int
    lines: list[OrderLineRead]
