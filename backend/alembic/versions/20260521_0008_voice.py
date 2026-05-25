"""voice picking: sessions + turns

Revision ID: 20260521_0008
Revises: 20260521_0007
Create Date: 2026-05-21

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20260521_0008"
down_revision = "20260521_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "voice_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("worker_code", sa.String(64), nullable=False, index=True),
        sa.Column("picklist_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("picklists.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("language", sa.String(8), nullable=False, server_default="en"),
        sa.Column("current_line_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(16), nullable=False, server_default="active", index=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "voice_turns",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("session_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("voice_sessions.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("picklist_line_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("picklist_lines.id", ondelete="SET NULL"), nullable=True),
        sa.Column("instruction_text", sa.String(500), nullable=False),
        sa.Column("expected_check_digit", sa.String(8), nullable=True),
        sa.Column("expected_quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("picker_said", sa.String(500), nullable=True),
        sa.Column("parsed_command", sa.String(16), nullable=True),
        sa.Column("parsed_quantity", sa.Integer(), nullable=True),
        sa.Column("parsed_check_digit", sa.String(8), nullable=True),
        sa.Column("accepted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("rejection_reason", sa.String(255), nullable=True),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("voice_turns")
    op.drop_table("voice_sessions")
