"""Single-use invitations, parent access and unique lesson charges."""
from alembic import op
import sqlalchemy as sa

revision = "0005_access_grants"
down_revision = "0004_shared_schema"


def upgrade():
    op.create_table("access_grants",
                    sa.Column("digest", sa.String(64), primary_key=True),
                    sa.Column("subject", sa.String(60), nullable=False, unique=True),
                    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
                    sa.Column("request_key", sa.String(100), unique=True))
    op.create_unique_constraint("uq_lesson_charge", "invoice_items", ["lesson_id"])


def downgrade():
    op.drop_constraint("uq_lesson_charge", "invoice_items", type_="unique")
    op.drop_table("access_grants")
