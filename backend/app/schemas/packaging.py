from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Timestamped


class CartonTypeCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    length_cm: int = Field(gt=0)
    width_cm: int = Field(gt=0)
    height_cm: int = Field(gt=0)
    max_weight_g: int = Field(gt=0)
    cost_cents: int = Field(default=0, ge=0)


class CartonTypeUpdate(BaseModel):
    name: str | None = None
    length_cm: int | None = Field(default=None, gt=0)
    width_cm: int | None = Field(default=None, gt=0)
    height_cm: int | None = Field(default=None, gt=0)
    max_weight_g: int | None = Field(default=None, gt=0)
    cost_cents: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class CartonTypeRead(Timestamped):
    code: str
    name: str
    length_cm: int
    width_cm: int
    height_cm: int
    max_weight_g: int
    cost_cents: int
    is_active: bool


class MeasureRequest(BaseModel):
    warehouse_id: UUID
    order_id: UUID | None = None
    carton_type_id: UUID | None = None
    length_cm: int = Field(gt=0)
    width_cm: int = Field(gt=0)
    height_cm: int = Field(gt=0)
    actual_weight_g: int = Field(gt=0)
    divisor: int = Field(default=5000, gt=0)
    captured_by: str | None = None


class PackageMeasurementRead(Timestamped):
    warehouse_id: UUID
    order_id: UUID | None
    carton_type_id: UUID | None
    length_cm: int
    width_cm: int
    height_cm: int
    actual_weight_g: int
    divisor: int
    dim_weight_g: int
    billable_weight_g: int
    captured_by: str | None


class CartonSuggestionRead(BaseModel):
    carton_type_id: UUID
    code: str
    name: str
    internal_volume_cm3: int
    max_weight_g: int
    dim_weight_g: int
    billable_weight_g: int
    cost_cents: int
    reason: str


class OrderRequirements(BaseModel):
    total_volume_cm3: int
    total_weight_g: int
    line_count: int
    unsized_skus: list[str]


class SuggestCartonResponse(BaseModel):
    requirements: OrderRequirements
    suggestions: list[CartonSuggestionRead]
