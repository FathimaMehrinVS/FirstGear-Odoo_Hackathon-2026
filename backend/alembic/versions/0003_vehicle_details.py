"""Align vehicle details and service status with the fleet contract."""

import sqlalchemy as sa
from alembic import op

revision = "0003_vehicle_details"
down_revision = "0002_create_vehicles"
branch_labels = None
depends_on = None

dates = ("insurance_expires_on", "puc_expires_on", "fitness_expires_on", "next_service_due_on")


def change_contract(upgrading):
    old, new = ("registration_number", "registration_no")
    before, after = ("maintenance", "in_service")
    if not upgrading:
        old, new = new, old
        before, after = after, before

    with op.batch_alter_table("vehicles") as batch:
        batch.drop_constraint("ck_vehicle_registration", type_="check")
        batch.drop_constraint("ck_vehicle_status", type_="check")
        if upgrading:
            batch.add_column(sa.Column("display_name", sa.String(30)))
        else:
            batch.drop_constraint("ck_vehicle_plate_length", type_="check")
            batch.drop_constraint("ck_vehicle_odometer", type_="check")

    if upgrading:
        op.execute("UPDATE vehicles SET display_name = registration_number")
    op.execute(f"UPDATE vehicles SET status = '{after}' WHERE status = '{before}'")

    with op.batch_alter_table("vehicles") as batch:
        batch.alter_column(old, new_column_name=new, type_=sa.String(15 if upgrading else 20))
        batch.alter_column("status", type_=sa.String(15 if upgrading else 16))
        batch.create_check_constraint("ck_vehicle_registration",
            f"{new} <> '' AND {new} = upper(replace(replace({new}, ' ', ''), '-', ''))")
        batch.create_check_constraint("ck_vehicle_status",
            f"status IN ('active', '{after}', 'breakdown', 'retired')")
        if upgrading:
            batch.alter_column("display_name", nullable=False)
            batch.add_column(sa.Column("model", sa.String(60)))
            batch.add_column(sa.Column("is_dual_control", sa.Boolean(), nullable=False,
                                       server_default=sa.false()))
            for field in dates:
                batch.add_column(sa.Column(field, sa.Date()))
            batch.add_column(sa.Column("odometer_km", sa.Integer()))
            batch.create_check_constraint("ck_vehicle_odometer", "odometer_km >= 0")
            batch.create_check_constraint("ck_vehicle_plate_length", "length(registration_no) <= 15")
        else:
            for field in (*dates, "display_name", "model", "is_dual_control", "odometer_km"):
                batch.drop_column(field)


def upgrade():
    if not op.get_context().as_sql:
        invalid = op.get_bind().scalar(sa.text(
            "SELECT count(*) FROM vehicles WHERE length(registration_number) > 15"))
        if invalid:
            raise ValueError("Correct vehicle registrations longer than 15 characters before upgrading")
    change_contract(True)


def downgrade():
    change_contract(False)
