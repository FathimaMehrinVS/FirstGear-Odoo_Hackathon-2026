"""Add weekly availability rules for instructors."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0008_instructor_availability"
down_revision = "0007_conversion_receipt_handoff"
branch_labels = None
depends_on = None


def upgrade():
    availability_json = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")
    with op.batch_alter_table("instructors") as batch:
        batch.add_column(sa.Column("weekly_availability", availability_json,
                                   nullable=False, server_default=sa.text("'[]'")))
        batch.add_column(sa.Column("availability_overrides", availability_json,
                                   nullable=False, server_default=sa.text("'[]'")))
        batch.add_column(sa.Column("availability_version", sa.Integer(),
                                   nullable=False, server_default="0"))


def downgrade():
    with op.batch_alter_table("instructors") as batch:
        batch.drop_column("availability_version")
        batch.drop_column("availability_overrides")
        batch.drop_column("weekly_availability")
