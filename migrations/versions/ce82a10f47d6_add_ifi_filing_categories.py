"""Capture the property/donation distinctions required by IFI declaration boxes."""

import sqlalchemy as sa
from alembic import op

revision = "ce82a10f47d6"
down_revision = "ba7f3e91c602"
branch_labels = None
depends_on = None


def upgrade():
    # Unknown historical categories stay unset rather than inventing filing boxes.
    with op.batch_alter_table("ifi_assets") as batch:
        batch.add_column(sa.Column("property_kind", sa.String(16), nullable=True))
        batch.create_check_constraint(
            "ck_ifi_property_kind", "property_kind IS NULL OR property_kind IN ('built', 'unbuilt')"
        )
    with op.batch_alter_table("ifi_donations") as batch:
        batch.add_column(sa.Column("recipient_location", sa.String(16), nullable=True))
        batch.create_check_constraint(
            "ck_ifi_recipient_location",
            "recipient_location IS NULL OR recipient_location IN ('france', 'europe')",
        )


def downgrade():
    with op.batch_alter_table("ifi_donations") as batch:
        batch.drop_constraint("ck_ifi_recipient_location", type_="check")
        batch.drop_column("recipient_location")
    with op.batch_alter_table("ifi_assets") as batch:
        batch.drop_constraint("ck_ifi_property_kind", type_="check")
        batch.drop_column("property_kind")
