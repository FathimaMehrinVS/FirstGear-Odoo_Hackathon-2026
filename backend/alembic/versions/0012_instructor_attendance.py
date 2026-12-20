"""Store daily instructor attendance."""
from alembic import op
import sqlalchemy as sa


revision = "0012_instructor_attendance"
down_revision = "0011_merge_enquiry_and_parking"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "instructor_attendance",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), primary_key=True),
        sa.Column("instructor_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                  sa.ForeignKey("instructors.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("attendance_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("instructor_id", "attendance_date", name="uq_instructor_attendance_day"),
        sa.CheckConstraint("status IN ('present','absent')", name="ck_instructor_attendance_status"),
    )
    op.create_index("ix_instructor_attendance_date", "instructor_attendance", ["attendance_date"])


def downgrade():
    op.drop_index("ix_instructor_attendance_date", table_name="instructor_attendance")
    op.drop_table("instructor_attendance")
