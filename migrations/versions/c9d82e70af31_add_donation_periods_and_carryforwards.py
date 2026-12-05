"""Add donation payment periods and manually entered carryforwards."""

import sqlalchemy as sa
from alembic import op

revision = "c9d82e70af31"
down_revision = "b6e92d41ac73"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("donation_statements") as batch:
        batch.add_column(
            sa.Column("payment_period", sa.String(16), nullable=False, server_default="annual")
        )
    op.execute(
        sa.text(
            """
        UPDATE donation_statements SET payment_period = 'before_change'
        WHERE (donation_type IN ('people_in_need', 'european_people_in_need')
               AND tax_return_id IN (SELECT id FROM tax_returns WHERE year = 2026))
           OR (donation_type = 'religious_heritage'
               AND tax_return_id IN (SELECT id FROM tax_returns WHERE year = 2024))
    """
        )
    )
    op.create_table(
        "donation_carryforwards",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "tax_return_id",
            sa.Integer(),
            sa.ForeignKey("tax_returns.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("origin_income_year", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.UniqueConstraint(
            "tax_return_id", "origin_income_year", name="uq_donation_carryforward_origin"
        ),
        sa.CheckConstraint("amount >= 0", name="ck_donation_carryforward_amount"),
    )


def downgrade():
    op.drop_table("donation_carryforwards")
    with op.batch_alter_table("donation_statements") as batch:
        batch.drop_column("payment_period")
