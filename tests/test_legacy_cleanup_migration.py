from pathlib import Path

import sqlalchemy as sa
from flask_migrate import downgrade, upgrade

from app import create_app, db
from app.family.models import Family, TaxReturn
from app.stocks.models import Stock
from config import TestingConfig

MIGRATIONS = str(Path(__file__).resolve().parents[1] / "migrations")
PREVIOUS = "ce82a10f47d6"
CLEANUP = "df04c9728a61"
LEGACY = {
    "projects",
    "tax_statements",
    "income_segments",
    "charity_segments",
    "retirementinvestment_segments",
    "servicecharges_segments",
    "fixedincomeinvestment_segments",
    "otherinvestments_segments",
    "shareholding_segments",
    "direct_stocks_plan",
    "direct_stocks",
    "rsu_plans",
    "rsu_stocks",
    "stockoption_plans",
    "stockoption_vestings",
    "sale_events",
}


def test_legacy_cleanup_upgrade_downgrade_and_reupgrade(tmp_path, monkeypatch):
    monkeypatch.setattr(
        TestingConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{tmp_path / 'migration.sqlite'}"
    )
    app = create_app("testing")
    with app.app_context():
        upgrade(directory=MIGRATIONS, revision=PREVIOUS)
        before = sa.inspect(db.engine)
        schemas = {
            table: [(c["name"], str(c["type"]), c["nullable"]) for c in before.get_columns(table)]
            for table in LEGACY
        }
        tables_before = set(before.get_table_names())
        with db.engine.begin() as conn:
            conn.execute(sa.text("INSERT INTO projects (id, name) VALUES (1, 'Legacy')"))
            conn.execute(
                sa.text("INSERT INTO sale_events (id, project_id, quantity) VALUES (1, 1, 12)")
            )
            conn.execute(sa.text("INSERT INTO families (id, is_archived) VALUES (1, 0)"))
        family = db.session.get(Family, 1)
        db.session.add_all(
            [TaxReturn(family=family, year=2025), Stock(family=family, name="Apple", symbol="AAPL")]
        )
        db.session.commit()
        upgrade(directory=MIGRATIONS, revision=CLEANUP)
        assert LEGACY.isdisjoint(sa.inspect(db.engine).get_table_names())
        assert set(sa.inspect(db.engine).get_table_names()) == tables_before - LEGACY
        with db.engine.connect() as conn:
            assert conn.execute(sa.text("SELECT COUNT(*) FROM families")).scalar_one() == 1
            assert conn.execute(sa.text("SELECT year FROM tax_returns")).scalar_one() == 2025
            assert conn.execute(sa.text("SELECT symbol FROM stocks")).scalar_one() == "AAPL"
            assert conn.execute(sa.text("PRAGMA foreign_key_check")).all() == []
        downgrade(directory=MIGRATIONS, revision=PREVIOUS)
        after = sa.inspect(db.engine)
        for table in LEGACY:
            assert [
                (c["name"], str(c["type"]), c["nullable"]) for c in after.get_columns(table)
            ] == schemas[table]
            with db.engine.connect() as conn:
                assert conn.execute(sa.text(f'SELECT COUNT(*) FROM "{table}"')).scalar_one() == 0
        for table, parent in [
            ("direct_stocks", "direct_stocks_plan"),
            ("rsu_stocks", "rsu_plans"),
            ("stockoption_vestings", "stockoption_plans"),
        ]:
            assert after.get_foreign_keys(table)[0]["referred_table"] == parent
        upgrade(directory=MIGRATIONS, revision=CLEANUP)
        assert LEGACY.isdisjoint(sa.inspect(db.engine).get_table_names())
        with db.engine.connect() as conn:
            assert conn.execute(sa.text("SELECT COUNT(*) FROM families")).scalar_one() == 1
            assert conn.execute(sa.text("SELECT year FROM tax_returns")).scalar_one() == 2025
            assert conn.execute(sa.text("SELECT symbol FROM stocks")).scalar_one() == "AAPL"
            assert conn.execute(sa.text("PRAGMA foreign_key_check")).all() == []
        db.session.remove()
        db.engine.dispose()


def test_fresh_database_upgrades_to_head(tmp_path, monkeypatch):
    monkeypatch.setattr(
        TestingConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{tmp_path / 'fresh.sqlite'}"
    )
    app = create_app("testing")
    with app.app_context():
        upgrade(directory=MIGRATIONS, revision="head")
        assert LEGACY.isdisjoint(sa.inspect(db.engine).get_table_names())
        with db.engine.connect() as conn:
            assert conn.execute(sa.text("PRAGMA foreign_key_check")).all() == []
        db.session.remove()
        db.engine.dispose()
