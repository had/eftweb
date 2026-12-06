"""Add manually entered securities loss opening balances."""

import sqlalchemy as sa
from alembic import op

revision = "e4a82d9c170b"
down_revision = "d7b93e1a420c"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "capital_loss_carryforwards",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "tax_return_id",
            sa.Integer(),
            sa.ForeignKey("tax_returns.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("origin_income_year", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.UniqueConstraint("tax_return_id", "origin_income_year", name="uq_capital_loss_origin"),
        sa.CheckConstraint("amount >= 0", name="ck_capital_loss_amount"),
    )


def downgrade():
    op.drop_table("capital_loss_carryforwards")
