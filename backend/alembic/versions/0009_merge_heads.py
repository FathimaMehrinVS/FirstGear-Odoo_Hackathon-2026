"""Merge the game, conversion, and availability migration branches."""

from typing import Sequence, Union


revision: str = "0009_merge_heads"
down_revision: Union[str, Sequence[str], None] = (
    "0007_merge_heads",
    "0008_instructor_availability",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
