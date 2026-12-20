"""Allow a prospect email to be collected before trial conversion."""

from alembic import op
import sqlalchemy as sa


revision = "0010_enquiry_email"
down_revision = "0009_merge_heads"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("enquiries", sa.Column("email", sa.String(length=160), nullable=True))


def downgrade():
    op.drop_column("enquiries", "email")
