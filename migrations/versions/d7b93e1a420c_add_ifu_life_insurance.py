"""Add 2CH and an optional IFU life-insurance share of 2BH."""

import sqlalchemy as sa
from alembic import op

revision = "d7b93e1a420c"
down_revision = "c9d82e70af31"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("ifu_statements") as batch:
        batch.add_column(sa.Column("box_2ch", sa.Numeric(12, 2), nullable=True))
        batch.add_column(sa.Column("life_insurance_2bh_share", sa.Numeric(12, 2), nullable=True))


def downgrade():
    with op.batch_alter_table("ifu_statements") as batch:
        batch.drop_column("life_insurance_2bh_share")
        batch.drop_column("box_2ch")
