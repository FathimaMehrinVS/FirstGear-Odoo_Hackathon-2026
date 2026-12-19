"""Persist stable CRM handoff references for future conversions."""
from alembic import op
import sqlalchemy as sa

revision = "0006_conversion_receipts"
down_revision = "0005_access_grants"


def upgrade():
    op.create_table("conversion_receipts",
        sa.Column("enquiry_id", sa.Integer, sa.ForeignKey("enquiries.id"), primary_key=True),
        sa.Column("enrollment_id", sa.Integer, sa.ForeignKey("enrollments.id"), nullable=False, unique=True),
        sa.Column("invoice_id", sa.Integer, sa.ForeignKey("invoices.id"), nullable=False, unique=True),
        sa.Column("request_key", sa.String(100), nullable=False, unique=True))


def downgrade():
    op.drop_table("conversion_receipts")
