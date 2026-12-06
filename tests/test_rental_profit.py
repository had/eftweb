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
def test_existing_rental_engine_uses_4ba_for_income_rfr_and_172_percent_social(year):
    rent_only = TaxSimulator(year, {TaxField.REAL_RENTAL_PROFIT_4BA: 10000})
    for field in (
        TaxField.RENTAL_INCOME_RESULT,
        TaxField.TOTAL_NET_INCOME,
        TaxField.TAXABLE_INCOME,
        TaxField.REFERENCE_FISCAL_INCOME,
    ):
        assert rent_only.state[field] == 10000
    assert rent_only.state[TaxField.DEDUCTION_10P_1] == 0
    assert rent_only.state[TaxField.DEDUCTION_10P_2] == 0
    assert rent_only.state[TaxField.NET_SOCIAL_TAXES] == 1720
    salary = {TaxField.SALARY_1_1AJ: 60000}
    baseline = TaxSimulator(year, salary)
    combined = TaxSimulator(year, {**salary, TaxField.REAL_RENTAL_PROFIT_4BA: 10000})
    assert (
        combined.state[TaxField.TAXABLE_INCOME] - baseline.state[TaxField.TAXABLE_INCOME] == 10000
    )
    assert (
        combined.state[TaxField.REFERENCE_FISCAL_INCOME]
        - baseline.state[TaxField.REFERENCE_FISCAL_INCOME]
        == 10000
    )
    assert combined.state[TaxField.NET_TAXES] - baseline.state[TaxField.NET_TAXES] == 3000
    assert (
        combined.state[TaxField.NET_SOCIAL_TAXES] - baseline.state[TaxField.NET_SOCIAL_TAXES]
        == 1720
    )


def test_zero_rental_profit_preserves_existing_calculation():
    inputs = {TaxField.SALARY_1_1AJ: 60000, TaxField.PROPERTY_GAIN_3VZ: 2000}
    baseline = TaxSimulator(2026, inputs)
    assert (
        TaxSimulator(2026, {**inputs, TaxField.REAL_RENTAL_PROFIT_4BA: 0}).state == baseline.state
    )


@pytest.fixture()
def rental_app(tmp_path, monkeypatch):
    monkeypatch.setattr(
        TestingConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{tmp_path / 'rental.sqlite'}"
    )
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture()
def rental_return(rental_app):
    tax_return = TaxReturn(family=Family(), year=2026, box_3vz=Decimal("2000.25"))
    db.session.add(tax_return)
    db.session.commit()
    return tax_return


@pytest.mark.parametrize("year", range(2021, 2028))
def test_rental_api_estimates_without_statements_and_preserves_sibling_fields(
    rental_app, rental_return, year
):
    rental_return.year = year
    db.session.commit()
    client = rental_app.test_client()
    base = f"/api/tax-returns/{rental_return.id}"
    url = base + "/annual-amounts"
    baseline = estimate_tax(rental_return.id)
    assert client.get(url).get_json() == {"box_3vz": "2000.25", "box_4ba": None}
    response = client.put(url, json={"box_4ba": "10000.00"})
    assert response.status_code == 200
    assert response.get_json() == {"box_3vz": "2000.25", "box_4ba": "10000.00"}
    assert client.get(url).get_json() == response.get_json()
    assert rental_return.to_dict()["box_4ba"] == "10000.00"
    result = client.get(base + "/estimation").get_json()
    assert result["tax_result"]["real_rental_profit_4BA"] == 10000
    assert result["tax_result"]["rental_income_result"] == 10000
    assert result["progressive_tax"]["taxable_income"] == 10000
    assert result["reference_fiscal_income"] == 12000.25
    assert result["net_social_taxes"] == 1720
    assert result["net_taxes"] == 0
    assert estimate_tax(rental_return.id) == result
    # Omitted fields survive updates in either direction and explicit clearing.
    assert client.put(url, json={}).get_json() == response.get_json()
    assert client.put(url, json={"box_3vz": "3000.50"}).get_json()["box_4ba"] == "10000.00"
    assert client.put(url, json={"box_4ba": 0}).get_json() == {
        "box_3vz": "3000.50",
        "box_4ba": "0.00",
    }
    assert (
        client.put(url, json={"box_3vz": "2000.25", "box_4ba": None}).get_json()["box_4ba"] is None
    )
    assert estimate_tax(rental_return.id) == baseline


@pytest.mark.parametrize("value", [-1, True, "NaN", "Infinity", "0.001", "10000000000", [], {}])
def test_invalid_rental_value_rolls_back_both_annual_amounts(rental_app, rental_return, value):
    client = rental_app.test_client()
    url = f"/api/tax-returns/{rental_return.id}/annual-amounts"
    previous = client.put(url, json={"box_4ba": "100.25"}).get_json()
    response = client.put(url, json={"box_3vz": "999.99", "box_4ba": value})
    assert response.status_code == 400
    assert client.get(url).get_json() == previous


def test_toggles_do_not_exclude_rental_profit_and_6qs_is_still_deferred(rental_app, rental_return):
    client = rental_app.test_client()
    url = f"/api/tax-returns/{rental_return.id}/annual-amounts"
    client.put(url, json={"box_4ba": "10000"})
    baseline = estimate_tax(rental_return.id)
    for flag in (
        "has_income_statements",
        "has_investment_statements",
        "has_stock_statements",
        "has_donation_statements",
    ):
        for value in (True, False):
            assert (
                client.put(f"/api/tax-returns/{rental_return.id}", json={flag: value}).status_code
                == 200
            )
            assert estimate_tax(rental_return.id) == baseline
    assert client.put(url, json={"box_6qs": 100}).status_code == 400
    assert client.get(url).get_json()["box_4ba"] == "10000.00"


def test_rental_archive_guards_and_database_failure_preserve_both_amounts(
    rental_app, rental_return, monkeypatch
):
    client = rental_app.test_client()
    url = f"/api/tax-returns/{rental_return.id}/annual-amounts"
    previous = client.put(url, json={"box_4ba": "10000"}).get_json()
    for archived in (rental_return, rental_return.family):
        archived.is_archived = True
        db.session.commit()
        assert client.get(url).status_code == 410
        assert client.put(url, json={"box_4ba": 0}).status_code == 410
        archived.is_archived = False
        db.session.commit()
    logger = Mock()
    monkeypatch.setitem(rental_app.__dict__, "logger", logger)

    def fail():
        raise SQLAlchemyError("simulated write failure")

    monkeypatch.setattr(db.session, "commit", fail)
    assert client.put(url, json={"box_3vz": 0, "box_4ba": 0}).status_code == 500
    assert client.get(url).get_json() == previous
    logger.exception.assert_called_once()


def test_4ba_migration_preserves_3vz_and_stock_openings(tmp_path, monkeypatch):
    monkeypatch.setattr("logging.config.fileConfig", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        TestingConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{tmp_path / 'migration.sqlite'}"
    )
    app = create_app("testing")
    directory = str(Path(__file__).resolve().parents[1] / "migrations")
    previous, revision = "f5c73b19a620", "a7d92e0c8431"
    with app.app_context():
        upgrade(directory=directory, revision=previous)
        with db.engine.begin() as conn:
            conn.execute(sa.text("INSERT INTO families (id) VALUES (1)"))
            conn.execute(
                sa.text("""INSERT INTO tax_returns (id, family_id, year, box_3vz, has_income_statements,
                has_donation_statements, has_investment_statements, has_stock_statements, is_archived)
                VALUES (1, 1, 2026, 2000.25, 0, 0, 0, 1, 0)""")
            )
            conn.execute(
                sa.text("""INSERT INTO capital_loss_carryforwards (tax_return_id, origin_income_year, amount)
                VALUES (1, 2024, 123.45)""")
            )
        upgrade(directory=directory, revision=revision)
        with db.engine.begin() as conn:
            assert conn.execute(sa.text("SELECT box_3vz, box_4ba FROM tax_returns")).one() == (
                2000.25,
                None,
            )
            conn.execute(sa.text("UPDATE tax_returns SET box_4ba=10000.50 WHERE id=1"))
            assert conn.execute(sa.text("SELECT box_4ba FROM tax_returns")).scalar_one() == 10000.50
            assert conn.execute(sa.text("PRAGMA foreign_key_check")).all() == []
        downgrade(directory=directory, revision=previous)
        assert "box_4ba" not in {
            col["name"] for col in sa.inspect(db.engine).get_columns("tax_returns")
        }
        with db.engine.connect() as conn:
            assert conn.execute(sa.text("SELECT box_3vz FROM tax_returns")).scalar_one() == 2000.25
            assert (
                conn.execute(sa.text("SELECT amount FROM capital_loss_carryforwards")).scalar_one()
                == 123.45
            )
        upgrade(directory=directory, revision=revision)
        db.session.remove()
        db.engine.dispose()
