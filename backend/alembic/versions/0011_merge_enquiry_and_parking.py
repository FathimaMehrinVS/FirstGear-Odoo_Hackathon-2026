"""Merge the enquiry email and parking attempt migration branches."""

from typing import Sequence, Union

revision: str = "0011_merge_enquiry_and_parking"
down_revision: Union[str, Sequence[str], None] = (
    "0010_enquiry_email",
    "0010_parking_attempts",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
