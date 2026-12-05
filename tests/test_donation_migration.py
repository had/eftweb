from pathlib import Path

import sqlalchemy as sa
from flask_migrate import downgrade, upgrade

from app import create_app, db
from config import TestingConfig

MIGRATIONS = str(Path(__file__).resolve().parents[1] / "migrations")
PREVIOUS = "b6e92d41ac73"
REVISION = "c9d82e70af31"


def test_donation_migration_preserves_amounts_defaults_earlier_and_roundtrips(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        TestingConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{tmp_path / 'migration.sqlite'}"
    )
    app = create_app("testing")
    with app.app_context():
        upgrade(directory=MIGRATIONS, revision=PREVIOUS)
        with db.engine.begin() as connection:
            connection.execute(sa.text("INSERT INTO families (id) VALUES (1)"))
            for year in (2024, 2025, 2026, 2027):
                connection.execute(
                    sa.text(
                        """
                    INSERT INTO tax_returns (id, family_id, year, has_income_statements,
                        has_donation_statements, has_investment_statements, has_stock_statements, is_archived)
                    VALUES (:year, 1, :year, 0, 1, 0, 0, 0)
                """
                    ),
                    {"year": year},
                )
                for category in (
                    "people_in_need",
                    "european_people_in_need",
                    "religious_heritage",
                    "public_interest",
                ):
                    connection.execute(
                        sa.text(
                            """
                        INSERT INTO donation_statements (tax_return_id, name, amount, donation_type)
                        VALUES (:year, 'Receipt', 123.45, :category)
                    """
                        ),
                        {"year": year, "category": category},
                    )
        upgrade(directory=MIGRATIONS, revision=REVISION)
        with db.engine.begin() as connection:
            rows = connection.execute(
                sa.text(
                    """
                SELECT tax_return_id, donation_type, amount, payment_period FROM donation_statements
            """
                )
            ).all()
            assert len(rows) == 16
            for year, category, amount, period in rows:
                assert amount == 123.45
                affected = (
                    year == 2026 and category in ("people_in_need", "european_people_in_need")
                ) or (year == 2024 and category == "religious_heritage")
                assert period == ("before_change" if affected else "annual")
            connection.execute(
                sa.text(
                    """
                INSERT INTO donation_carryforwards (tax_return_id, origin_income_year, amount)
                VALUES (2026, 2024, 100)
            """
                )
            )
            assert connection.execute(sa.text("PRAGMA foreign_key_check")).all() == []
        downgrade(directory=MIGRATIONS, revision=PREVIOUS)
        assert "donation_carryforwards" not in sa.inspect(db.engine).get_table_names()
        assert "payment_period" not in {
            column["name"] for column in sa.inspect(db.engine).get_columns("donation_statements")
        }
        with db.engine.connect() as connection:
            assert (
                connection.execute(sa.text("SELECT count(*) FROM donation_statements")).scalar_one()
                == 16
            )
        upgrade(directory=MIGRATIONS, revision=REVISION)
        db.session.remove()
        db.engine.dispose()
