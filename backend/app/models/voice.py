from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPKMixin

VOICE_SESSION_STATUSES = ("active", "paused", "complete", "abandoned")
VOICE_LANGUAGES = ("en", "es", "fr", "de")
VOICE_COMMANDS = ("confirm", "short", "skip", "repeat", "unknown")


class VoiceSession(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "voice_sessions"

    worker_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    picklist_id: Mapped[UUID] = mapped_column(
        ForeignKey("picklists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="en")
    current_line_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    turns: Mapped[list["VoiceTurn"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class VoiceTurn(Base, UUIDPKMixin, TimestampMixin):
    """A single instruction-and-response cycle within a session."""

    __tablename__ = "voice_turns"

    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("voice_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    picklist_line_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("picklist_lines.id", ondelete="SET NULL"), nullable=True
    )
    instruction_text: Mapped[str] = mapped_column(String(500), nullable=False)
    expected_check_digit: Mapped[str | None] = mapped_column(String(8), nullable=True)
    expected_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    picker_said: Mapped[str | None] = mapped_column(String(500), nullable=True)
    parsed_command: Mapped[str | None] = mapped_column(String(16), nullable=True)
    parsed_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    parsed_check_digit: Mapped[str | None] = mapped_column(String(8), nullable=True)
    accepted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rejection_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    session: Mapped[VoiceSession] = relationship(back_populates="turns")
