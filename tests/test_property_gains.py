from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
import sqlalchemy as sa
from flask_migrate import downgrade, upgrade
from sqlalchemy.exc import SQLAlchemyError

from app import create_app, db
from app.family.models import Family, TaxReturn
from app.service.tax_service import estimate_tax
from config import TestingConfig
from easyfrenchtax import TaxField, TaxSimulator


@pytest.mark.parametrize("year", range(2021, 2028))
def test_3vz_increases_only_rfr_and_is_not_offset_by_securities_losses(year):
    inputs = {
        TaxField.SALARY_1_1AJ: 60000,
        TaxField.CAPITAL_GAIN_3VG: 1000,
        TaxField.CAPITAL_LOSS_3VH: 2000,
        TaxField.CHARITY_DONATION_7UF: 15000,
    }
    openings = {year - 3: 5000}
    baseline = TaxSimulator(year, inputs, capital_loss_carryforwards=openings)
    actual = TaxSimulator(
        year,
        {**inputs, TaxField.PROPERTY_GAIN_3VZ: 10000},
        capital_loss_carryforwards=openings,
    )
    expected = dict(baseline.state)
    expected[TaxField.PROPERTY_GAIN_3VZ] = 10000
    expected[TaxField.REFERENCE_FISCAL_INCOME] += 10000
    assert dict(actual.state) == expected
    assert actual.donations == baseline.donations
    assert actual.capital_gains == baseline.capital_gains
    assert actual.flags == baseline.flags


@pytest.mark.parametrize("value", [0, "0", Decimal("0.00")])
def test_zero_3vz_preserves_the_existing_result(value):
    baseline = TaxSimulator(2026, {})
    actual = TaxSimulator(2026, {TaxField.PROPERTY_GAIN_3VZ: value})
    assert actual.state[TaxField.REFERENCE_FISCAL_INCOME] == 0
    assert actual.state[TaxField.NET_TAXES] == baseline.state[TaxField.NET_TAXES]
    assert actual.state[TaxField.NET_SOCIAL_TAXES] == baseline.state[TaxField.NET_SOCIAL_TAXES]


@pytest.mark.parametrize("value", [-1, True, None, "NaN", "Infinity"])
def test_engine_rejects_invalid_property_gains(value):
    with pytest.raises(ValueError, match="3VZ"):
        TaxSimulator(2026, {TaxField.PROPERTY_GAIN_3VZ: value})


@pytest.fixture()
def property_app(tmp_path, monkeypatch):
    monkeypatch.setattr(
        TestingConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{tmp_path / '3vz.sqlite'}"
    )
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture()
def property_return(property_app):
    tax_return = TaxReturn(family=Family(), year=2026)
    db.session.add(tax_return)
    db.session.commit()
    return tax_return


@pytest.mark.parametrize("year", range(2021, 2028))
def test_annual_api_and_estimate_work_without_any_statement_groups(
    property_app, property_return, year
):
    property_return.year = year
    db.session.commit()
    client = property_app.test_client()
    base = f"/api/tax-returns/{property_return.id}"
    assert client.get(base + "/annual-amounts").get_json() == {"box_3vz": None, "box_4ba": None}
    response = client.put(base + "/annual-amounts", json={"box_3vz": "10000.25"})
    assert response.status_code == 200
    assert response.get_json() == {"box_3vz": "10000.25", "box_4ba": None}
    assert client.get(base + "/annual-amounts").get_json() == response.get_json()
    assert property_return.to_dict()["box_3vz"] == "10000.25"
    result = client.get(base + "/estimation").get_json()
    assert result["reference_fiscal_income"] == 10000.25
    assert result["net_taxes"] == result["net_social_taxes"] == 0
    assert result["tax_result"]["property_gain_3VZ"] == 10000.25
    assert estimate_tax(property_return.id) == result
    # A partial update retains omitted amounts, and null explicitly clears one.
    assert client.put(base + "/annual-amounts", json={}).get_json() == response.get_json()
    assert client.put(base + "/annual-amounts", json={"box_3vz": 0}).get_json() == {
        "box_3vz": "0.00",
        "box_4ba": None,
    }
    assert client.put(base + "/annual-amounts", json={"box_3vz": None}).get_json() == {
        "box_3vz": None,
        "box_4ba": None,
    }
    assert estimate_tax(property_return.id)["reference_fiscal_income"] == 0


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        "100",
        {"box_4be": 10},
        {"box_3vz": 100, "box_6qs": 10},
        *(
            {"box_3vz": value}
            for value in [-1, True, "NaN", "Infinity", "0.001", "10000000000", [], {}]
        ),
    ],
)
def test_invalid_annual_updates_preserve_the_saved_value(property_app, property_return, payload):
    client = property_app.test_client()
    url = f"/api/tax-returns/{property_return.id}/annual-amounts"
    assert client.put(url, json={"box_3vz": "123.45"}).status_code == 200
    assert client.put(url, json=payload).status_code == 400
    assert client.get(url).get_json() == {"box_3vz": "123.45", "box_4ba": None}


def test_archived_and_missing_returns_are_protected(property_app, property_return):
    client = property_app.test_client()
    url = f"/api/tax-returns/{property_return.id}/annual-amounts"
    property_return.box_3vz = Decimal("100")
    for archived in (property_return, property_return.family):
        archived.is_archived = True
        db.session.commit()
        assert client.get(url).status_code == 410
        assert client.put(url, json={"box_3vz": 200}).status_code == 410
        assert property_return.box_3vz == 100
        archived.is_archived = False
        db.session.commit()
    assert client.get("/api/tax-returns/99999/annual-amounts").status_code == 404
    assert client.put("/api/tax-returns/99999/annual-amounts", json={}).status_code == 404


def test_failed_annual_write_preserves_the_amount(property_app, property_return, monkeypatch):
    logger = Mock()
    monkeypatch.setitem(property_app.__dict__, "logger", logger)
    client = property_app.test_client()
    url = f"/api/tax-returns/{property_return.id}/annual-amounts"
    assert client.put(url, json={"box_3vz": 100}).status_code == 200

    def fail():
        raise SQLAlchemyError("simulated write failure")

    monkeypatch.setattr(db.session, "commit", fail)
    assert client.put(url, json={"box_3vz": 200}).status_code == 500
    assert client.get(url).get_json() == {"box_3vz": "100.00", "box_4ba": None}
    logger.exception.assert_called_once()


def test_3vz_migration_preserves_existing_returns_and_stock_balances(tmp_path, monkeypatch):
    monkeypatch.setattr("logging.config.fileConfig", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        TestingConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{tmp_path / 'migration.sqlite'}"
    )
    app = create_app("testing")
    directory = str(Path(__file__).resolve().parents[1] / "migrations")
    previous, revision = "e4a82d9c170b", "f5c73b19a620"
    with app.app_context():
        upgrade(directory=directory, revision=previous)
        with db.engine.begin() as conn:
            conn.execute(sa.text("INSERT INTO families (id) VALUES (1)"))
            conn.execute(
                sa.text("""INSERT INTO tax_returns (id, family_id, year, has_income_statements,
                has_donation_statements, has_investment_statements, has_stock_statements, is_archived)
                VALUES (1, 1, 2026, 0, 0, 0, 1, 0)""")
            )
            conn.execute(
                sa.text("""INSERT INTO capital_loss_carryforwards (tax_return_id, origin_income_year, amount)
                VALUES (1, 2024, 123.45)""")
            )
        upgrade(directory=directory, revision=revision)
        with db.engine.begin() as conn:
            assert conn.execute(sa.text("SELECT box_3vz FROM tax_returns")).scalar_one() is None
            conn.execute(sa.text("UPDATE tax_returns SET box_3vz=10000.25 WHERE id=1"))
            assert conn.execute(sa.text("SELECT box_3vz FROM tax_returns")).scalar_one() == 10000.25
            assert conn.execute(sa.text("PRAGMA foreign_key_check")).all() == []
        downgrade(directory=directory, revision=previous)
        assert "box_3vz" not in {
            col["name"] for col in sa.inspect(db.engine).get_columns("tax_returns")
        }
        with db.engine.connect() as conn:
            assert conn.execute(sa.text("SELECT year FROM tax_returns")).scalar_one() == 2026
            assert (
                conn.execute(sa.text("SELECT amount FROM capital_loss_carryforwards")).scalar_one()
                == 123.45
            )
        upgrade(directory=directory, revision=revision)
        db.session.remove()
        db.engine.dispose()
