"""Merge the Road Rush and conversion migration branches."""

from typing import Sequence, Union


revision: str = "0007_merge_heads"
down_revision: Union[str, Sequence[str], None] = (
    "0005_game_checkpoint_events",
    "0006_conversion_receipts",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
