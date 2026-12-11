"""Add opt-in annual IFI property, debt and donation snapshots."""

import sqlalchemy as sa
from alembic import op

revision = "ba7f3e91c602"
down_revision = "a7d92e0c8431"
branch_labels = None
depends_on = None


def row_columns():
    return [
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "declaration_id",
            sa.Integer,
            sa.ForeignKey("real_estate_fortunes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer, nullable=False),
    ]


def upgrade():
    with op.batch_alter_table("tax_returns") as batch:
        batch.add_column(
            sa.Column(
                "has_real_estate_fortune", sa.Boolean, nullable=False, server_default=sa.false()
            )
        )
    op.create_table(
        "real_estate_fortunes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "tax_return_id",
            sa.Integer,
            sa.ForeignKey("tax_returns.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("reviewed", sa.Boolean, nullable=False),
        sa.Column("previous_deadline", sa.Date),
        sa.Column("current_deadline", sa.Date),
        sa.Column("donation_window_confirmed", sa.Boolean, nullable=False),
        sa.Column("deadline_context", sa.String(256), nullable=False),
        sa.Column("debt_limit_exception_reason", sa.String(1000), nullable=False),
    )
    op.create_table(
        "ifi_assets",
        *row_columns(),
        sa.Column(
            "source_property_id",
            sa.Integer,
            sa.ForeignKey("real_estate_properties.id", ondelete="SET NULL"),
        ),
        sa.Column("name", sa.String(256), nullable=False),
        sa.Column("value", sa.Numeric(14, 2), nullable=False),
        sa.Column("is_principal_home", sa.Boolean, nullable=False),
        sa.CheckConstraint("value >= 0 AND value < 1000000000000", name="ck_ifi_asset_value"),
        sa.UniqueConstraint("declaration_id", "source_property_id", name="uq_ifi_source_property"),
        sa.UniqueConstraint("declaration_id", "id", name="uq_ifi_asset_owner"),
    )
    op.create_index(
        "uq_ifi_principal_home",
        "ifi_assets",
        ["declaration_id"],
        unique=True,
        sqlite_where=sa.text("is_principal_home = 1"),
        postgresql_where=sa.text("is_principal_home = true"),
    )
    op.create_table(
        "ifi_debts",
        *row_columns(),
        sa.Column("asset_id", sa.String(64), nullable=False),
        sa.Column("description", sa.String(256), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("outstanding_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("eligible_amount", sa.Numeric(14, 2), nullable=False),
        sa.ForeignKeyConstraint(
            ["declaration_id", "asset_id"],
            ["ifi_assets.declaration_id", "ifi_assets.id"],
            name="fk_ifi_debt_asset",
        ),
        sa.CheckConstraint(
            "outstanding_amount >= 0 AND outstanding_amount < 1000000000000 AND eligible_amount >= 0 AND eligible_amount <= outstanding_amount",
            name="ck_ifi_debt_amount",
        ),
    )
    op.create_table(
        "ifi_donations",
        *row_columns(),
        sa.Column("recipient", sa.String(256), nullable=False),
        sa.Column("payment_date", sa.Date, nullable=False),
        sa.Column("receipt_reference", sa.String(256), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column(
            "income_donation_id",
            sa.Integer,
            sa.ForeignKey("donation_statements.id", ondelete="SET NULL"),
        ),
        sa.CheckConstraint("amount >= 0 AND amount < 1000000000000", name="ck_ifi_donation_amount"),
    )


def downgrade():
    for table in ("ifi_donations", "ifi_debts", "ifi_assets", "real_estate_fortunes"):
        op.drop_table(table)
    with op.batch_alter_table("tax_returns") as batch:
        batch.drop_column("has_real_estate_fortune")
