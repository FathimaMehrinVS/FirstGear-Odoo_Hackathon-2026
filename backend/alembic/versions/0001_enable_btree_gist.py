"""Enable GiST equality comparisons for lesson booking constraints."""

from alembic import op

revision = "0001_enable_btree_gist"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    if op.get_context().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")


def downgrade():
    # The extension may predate this project or support other schemas.
    pass
