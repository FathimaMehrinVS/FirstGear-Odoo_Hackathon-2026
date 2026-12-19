"""Create the fleet records used by lesson scheduling."""

import sqlalchemy as sa
from alembic import op

revision = "0002_create_vehicles"
down_revision = "0001_enable_btree_gist"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "vehicles",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), primary_key=True),
        sa.Column("registration_number", sa.String(20), nullable=False, unique=True),
        sa.Column("vehicle_type", sa.String(10), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("vehicle_type IN ('car', 'scooter')", name="ck_vehicle_type"),
        sa.CheckConstraint(
            "status IN ('active', 'maintenance', 'breakdown', 'retired')",
            name="ck_vehicle_status",
        ),
        sa.CheckConstraint(
            "registration_number <> '' AND registration_number = "
            "upper(replace(replace(registration_number, ' ', ''), '-', ''))",
            name="ck_vehicle_registration",
        ),
    )


def downgrade():
    op.drop_table("vehicles")
