"""Persist activation and licensing handoff outcomes for conversion retries."""
from alembic import op
import sqlalchemy as sa

revision = "0007_conversion_receipt_handoff"
down_revision = "0006_conversion_receipts"


def upgrade():
    with op.batch_alter_table("conversion_receipts") as batch:
        batch.add_column(sa.Column(
            "licence_application_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=True))
        batch.add_column(sa.Column(
            "activation_state", sa.String(length=10), server_default="pending", nullable=False))
        batch.create_foreign_key(
            "fk_conversion_receipts_licence_application_id",
            "licence_applications", ["licence_application_id"], ["id"])


def downgrade():
    with op.batch_alter_table("conversion_receipts") as batch:
        batch.drop_constraint("fk_conversion_receipts_licence_application_id", type_="foreignkey")
        batch.drop_column("activation_state")
        batch.drop_column("licence_application_id")
