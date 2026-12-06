"""Add the nullable annual net unfurnished rental profit (4BA)."""

import sqlalchemy as sa
from alembic import op

revision = "a7d92e0c8431"
down_revision = "f5c73b19a620"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("tax_returns") as batch:
        batch.add_column(sa.Column("box_4ba", sa.Numeric(12, 2), nullable=True))


def downgrade():
    with op.batch_alter_table("tax_returns") as batch:
        batch.drop_column("box_4ba")
