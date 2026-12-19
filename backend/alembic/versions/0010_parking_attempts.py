"""Store learner parking practice attempts."""
from alembic import op
import sqlalchemy as sa

revision = "0010_parking_attempts"
down_revision = "0009_merge_heads"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "parking_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("learner_id", sa.Integer(), sa.ForeignKey("learners.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("attempt_key", sa.String(36), nullable=False),
        sa.Column("telemetry", sa.JSON(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("learner_id", "attempt_key", name="uq_parking_attempt_key"),
        sa.CheckConstraint("score >= 0 AND score <= 100", name="ck_parking_score"),
    )
    op.create_index("ix_parking_attempts_learner_id", "parking_attempts", ["learner_id"])


def downgrade():
    op.drop_index("ix_parking_attempts_learner_id", table_name="parking_attempts")
    op.drop_table("parking_attempts")
