from pathlib import Path

import sqlalchemy as sa
from flask_migrate import downgrade, upgrade

from app import create_app, db
from config import TestingConfig

MIGRATIONS = str(Path(__file__).resolve().parents[1] / "migrations")
PREVIOUS = "c9d82e70af31"
REVISION = "d7b93e1a420c"


def test_ifu_migration_preserves_existing_amounts_and_roundtrips(tmp_path, monkeypatch):
    monkeypatch.setattr(
        TestingConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{tmp_path / 'ifu.sqlite'}"
    )
    app = create_app("testing")
    with app.app_context():
        upgrade(directory=MIGRATIONS, revision=PREVIOUS)
        with db.engine.begin() as conn:
            conn.execute(sa.text("INSERT INTO families (id) VALUES (1)"))
            conn.execute(
                sa.text("""
                INSERT INTO tax_returns (id, family_id, year, has_income_statements,
                    has_donation_statements, has_investment_statements, has_stock_statements, is_archived)
                VALUES (1, 1, 2026, 0, 0, 1, 0, 0)
            """)
            )
            conn.execute(
                sa.text("""
                INSERT INTO ifu_statements (id, tax_return_id, title, box_2tr, box_2dh, box_2zz)
                VALUES (1, 1, 'Existing IFU', 123.45, 600, 700)
            """)
            )
        upgrade(directory=MIGRATIONS, revision=REVISION)
        with db.engine.begin() as conn:
            row = conn.execute(
                sa.text(
                    "SELECT box_2tr, box_2dh, box_2zz, box_2ch, life_insurance_2bh_share FROM ifu_statements"
                )
            ).one()
            assert tuple(row) == (123.45, 600, 700, None, None)
            conn.execute(
                sa.text(
                    "UPDATE ifu_statements SET box_2ch=3000.50, life_insurance_2bh_share=0 WHERE id=1"
                )
            )
            assert conn.execute(sa.text("PRAGMA foreign_key_check")).all() == []
        downgrade(directory=MIGRATIONS, revision=PREVIOUS)
        assert "box_2ch" not in {
            col["name"] for col in sa.inspect(db.engine).get_columns("ifu_statements")
        }
        with db.engine.connect() as conn:
            assert conn.execute(
                sa.text("SELECT box_2tr, box_2dh, box_2zz FROM ifu_statements")
            ).one() == (123.45, 600, 700)
        upgrade(directory=MIGRATIONS, revision=REVISION)
        db.session.remove()
        db.engine.dispose()
