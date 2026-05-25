from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Timestamped


class VoiceSessionStart(BaseModel):
    worker_code: str = Field(min_length=1, max_length=64)
    picklist_id: UUID
    language: str = Field(default="en", pattern="^(en|es|fr|de)$")


class VoiceSessionRead(Timestamped):
    worker_code: str
    picklist_id: UUID
    language: str
    current_line_index: int
    status: str
    ended_at: datetime | None


class VoiceInstruction(BaseModel):
    session_id: UUID
    line_index: int
    picklist_line_id: UUID | None
    instruction_text: str
    expected_check_digit: str | None
    expected_quantity: int
    has_next: bool


class VoiceRespond(BaseModel):
    picker_said: str = Field(min_length=1, max_length=500)


class VoiceTurnRead(Timestamped):
    session_id: UUID
    picklist_line_id: UUID | None
    instruction_text: str
    expected_check_digit: str | None
    expected_quantity: int
    picker_said: str | None
    parsed_command: str | None
    parsed_quantity: int | None
    parsed_check_digit: str | None
    accepted: bool
    rejection_reason: str | None
    responded_at: datetime | None


class VoiceRespondResult(BaseModel):
    turn: VoiceTurnRead
    next: VoiceInstruction | None
