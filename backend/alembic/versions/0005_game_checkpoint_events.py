"""Persist Road Rush driving checkpoint results.

Revision ID: 0005_game_checkpoint_events
Revises: 0004_shared_schema
Create Date: 2026-12-19
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_game_checkpoint_events"
down_revision: Union[str, Sequence[str], None] = "0004_shared_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "game_checkpoint_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("checkpoint_code", sa.String(length=12), nullable=False),
        sa.Column("speed_kmh", sa.Float(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("checkpoint_code IN ('speed','stop')", name="ck_game_checkpoint_code"),
        sa.CheckConstraint("speed_kmh >= 0 AND speed_kmh <= 200", name="ck_game_checkpoint_speed"),
        sa.ForeignKeyConstraint(["session_id"], ["game_sessions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", "checkpoint_code", name="uq_game_checkpoint_session_code"),
    )
    op.create_index(op.f("ix_game_checkpoint_events_session_id"), "game_checkpoint_events", ["session_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_game_checkpoint_events_session_id"), table_name="game_checkpoint_events")
    op.drop_table("game_checkpoint_events")
