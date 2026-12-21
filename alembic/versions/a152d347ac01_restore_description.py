"""Restore the description used by the article model and recommendations."""
from alembic import op
import sqlalchemy as sa

revision = "a152d347ac01"
down_revision = "211facacb796"
branch_labels = None
depends_on = None


def upgrade():
    if not any(c["name"] == "description" for c in sa.inspect(op.get_bind()).get_columns("articles")):
        op.add_column("articles", sa.Column("description", sa.Text(), nullable=True))


def downgrade():
    op.drop_column("articles", "description")
