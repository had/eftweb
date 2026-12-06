from pathlib import Path

import pytest
import sqlalchemy as sa
from flask_migrate import downgrade, upgrade

from app import create_app, db
from config import TestingConfig

MIGRATIONS = str(Path(__file__).resolve().parents[1] / "migrations")
PREVIOUS = "d7b93e1a420c"
REVISION = "e4a82d9c170b"


def test_loss_migration_preserves_sources_and_enforces_balance_constraints(tmp_path, monkeypatch):
    # Alembic's fileConfig disables application loggers globally. Keep this
    # schema test from changing logging for the rest of the test suite.
    monkeypatch.setattr("logging.config.fileConfig", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        TestingConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{tmp_path / 'migration.sqlite'}"
    )
    app = create_app("testing")
    with app.app_context():
        upgrade(directory=MIGRATIONS, revision=PREVIOUS)
        with db.engine.begin() as conn:
            conn.execute(sa.text("INSERT INTO families (id) VALUES (1)"))
            conn.execute(
                sa.text("""INSERT INTO tax_returns (id, family_id, year, has_income_statements,
                has_donation_statements, has_investment_statements, has_stock_statements, is_archived)
                VALUES (1, 1, 2026, 0, 0, 0, 1, 0)""")
            )
            conn.execute(
                sa.text("""INSERT INTO capital_gain_statements (id, tax_return_id, title,
                computed, reported, metadata_snapshot) VALUES (1, 1, 'Saved source', '{}',
                :reported, '{}')"""),
                {"reported": '{"capital_result":"8000"}'},
            )
        upgrade(directory=MIGRATIONS, revision=REVISION)
        with db.engine.begin() as conn:
            assert (
                conn.execute(
                    sa.text("SELECT count(*) FROM capital_loss_carryforwards")
                ).scalar_one()
                == 0
            )
            conn.execute(
                sa.text(
                    "INSERT INTO capital_loss_carryforwards (tax_return_id, origin_income_year, amount) VALUES (1, 2024, 123.45)"
                )
            )
            assert (
                conn.execute(sa.text("SELECT amount FROM capital_loss_carryforwards")).scalar_one()
                == 123.45
            )
            assert conn.execute(sa.text("PRAGMA foreign_key_check")).all() == []
        for origin, value in ((2024, 10), (2023, -1)):
            with pytest.raises(sa.exc.IntegrityError), db.engine.begin() as conn:
                conn.execute(
                    sa.text(
                        "INSERT INTO capital_loss_carryforwards (tax_return_id, origin_income_year, amount) VALUES (1, :origin, :value)"
                    ),
                    {"origin": origin, "value": value},
                )
        downgrade(directory=MIGRATIONS, revision=PREVIOUS)
        assert "capital_loss_carryforwards" not in sa.inspect(db.engine).get_table_names()
        with db.engine.connect() as conn:
            assert (
                conn.execute(sa.text("SELECT reported FROM capital_gain_statements")).scalar_one()
                == '{"capital_result":"8000"}'
            )
        upgrade(directory=MIGRATIONS, revision=REVISION)
        db.session.remove()
        db.engine.dispose()
