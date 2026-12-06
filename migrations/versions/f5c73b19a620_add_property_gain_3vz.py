"""Add the nullable annual already-taxed property gain (3VZ)."""

import sqlalchemy as sa
from alembic import op

revision = "f5c73b19a620"
down_revision = "e4a82d9c170b"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("tax_returns") as batch:
        batch.add_column(sa.Column("box_3vz", sa.Numeric(12, 2), nullable=True))


def downgrade():
    with op.batch_alter_table("tax_returns") as batch:
        batch.drop_column("box_3vz")
