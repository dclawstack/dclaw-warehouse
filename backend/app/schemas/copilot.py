from pydantic import BaseModel, Field


class CopilotChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class CopilotSuggestion(BaseModel):
    title: str
    rationale: str = ""


class CopilotChatResponse(BaseModel):
    answer: str
    suggestions: list[CopilotSuggestion]
    provider: str
    model: str


class CopilotContext(BaseModel):
    warehouse_count: int
    open_orders: int
    in_progress_picklists: int
    pending_asns: int
    low_stock_skus: list[dict] = []
    sample_open_orders: list[dict] = []
    sample_pending_asns: list[dict] = []
