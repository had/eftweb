from decimal import Decimal
from unittest.mock import Mock

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app import create_app, db
from app.family.models import CapitalGainStatement, CapitalLossCarryforward, Family, TaxReturn
from app.service.tax_service import estimate_tax
from config import TestingConfig
from easyfrenchtax import TaxField, TaxSimulator
from easyfrenchtax.capital_gains import calculate_capital_gains, validate_loss_balances


@pytest.mark.parametrize("year", range(2021, 2028))
def test_current_losses_then_oldest_openings_use_one_base_for_tax_social_and_rfr(year):
    opening = {year - 3: Decimal("2000"), year - 11: Decimal("1000")}
    sim = TaxSimulator(
        year,
        {TaxField.CAPITAL_GAIN_3VG: 10000, TaxField.CAPITAL_LOSS_3VH: 2000},
        capital_loss_carryforwards=opening,
    )
    result = sim.capital_gains
    assert result["taxable_gain"] == 5000
    assert result["used"] == 3000
    assert [row["consumed"] for row in result["carryforwards"]] == [1000, 2000]
    assert result["declaration_boxes"] == {"3VG": 5000, "3VH": 0}
    assert sim.state[TaxField.CAPITAL_GAIN_3VG] == 10000  # Original input preserved.
    assert sim.state[TaxField.CAPITAL_LOSS_3VH] == 2000
    assert sim.state[TaxField.NET_TAXES] == 640
    assert sim.state[TaxField.REFERENCE_FISCAL_INCOME] == 5000
    assert sim.state[TaxField.NET_SOCIAL_TAXES] == (930 if year >= 2026 else 860)
    assert opening == {year - 3: Decimal("2000"), year - 11: Decimal("1000")}


def test_expiry_and_new_loss_generate_closing_balances_without_mutating_openings():
    opening = {2015: 1000, 2024: 3000}
    result = calculate_capital_gains(2026, 200, 600, opening)
    assert result["declaration_boxes"] == {"3VG": 0, "3VH": 400}
    assert result["current_year_loss"] == 400
    assert result["used"] == 0
    assert result["remaining"] == 3400
    assert result["expiring"] == 1000
    assert result["closing_balances"] == [
        {"origin_income_year": 2024, "amount": 3000},
        {"origin_income_year": 2025, "amount": 400},
    ]
    assert result["carryforwards"][0]["final_income_year"] == 2025
    assert result["carryforwards"][-1]["final_income_year"] == 2035
    assert result["carryforwards"][-1]["generated"] == 400
    assert calculate_capital_gains(2026, 200, 600, opening) == result
    assert opening == {2015: 1000, 2024: 3000}


def test_last_year_balance_can_be_used_before_expiring_and_other_balances_survive():
    result = calculate_capital_gains(2026, 700, opening_balances={2015: 1000, 2016: 2000})
    assert result["used"] == 700
    assert result["expiring"] == 300
    assert result["remaining"] == 2000
    assert result["taxable_gain"] == 0
    assert result["closing_balances"] == [{"origin_income_year": 2016, "amount": 2000}]


def test_fractional_openings_keep_decimal_arithmetic_and_no_gain_is_still_reported():
    result = calculate_capital_gains(2026, opening_balances={2023: "0.10", 2024: "0.20"})
    assert result["remaining"] == 0.30
    assert result["taxable_gain"] == result["used"] == 0


@pytest.mark.parametrize("origin", [2014, 2025, True, "2024", 2024.0])
def test_openings_accept_only_the_preceding_ten_income_years(origin):
    with pytest.raises(ValueError, match="preceding ten"):
        validate_loss_balances(2026, {origin: 10})


@pytest.mark.parametrize("value", [-1, True, None, "NaN", "Infinity", "0.001", "10000000000"])
def test_opening_amount_validation(value):
    with pytest.raises(ValueError):
        validate_loss_balances(2026, {2024: value})


def test_unsupported_years_fail_for_active_inputs_but_preserve_empty_fallback():
    with pytest.raises(ValueError, match="2099"):
        calculate_capital_gains(2099, 100)
    assert TaxSimulator(2099, {}).capital_gains["taxable_gain"] == 0


def test_excess_losses_do_not_offset_other_income_or_acquisition_gains():
    fields = {
        TaxField.SALARY_1_1AJ: 60000,
        TaxField.DIVIDENDS_2DC: 1000,
        TaxField.REAL_RENTAL_PROFIT_4BA: 1000,
        TaxField.TAXABLE_ACQUISITION_GAIN_1TZ: 1000,
    }
    baseline = TaxSimulator(2026, fields)
    with_losses = TaxSimulator(
        2026, {**fields, TaxField.CAPITAL_LOSS_3VH: 10000}, capital_loss_carryforwards={2024: 5000}
    )
    for field in (
        TaxField.TAXABLE_INCOME,
        TaxField.REFERENCE_FISCAL_INCOME,
        TaxField.NET_TAXES,
        TaxField.NET_SOCIAL_TAXES,
    ):
        assert with_losses.state[field] == baseline.state[field]


@pytest.fixture()
def loss_app(tmp_path, monkeypatch):
    monkeypatch.setattr(
        TestingConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{tmp_path / 'loss.sqlite'}"
    )
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture()
def loss_return(loss_app):
    tax_return = TaxReturn(
        family=Family(),
        year=2026,
        has_stock_statements=True,
        capital_gain_statements=[
            CapitalGainStatement(title="Current year", reported={"capital_result": "8000"})
        ],
    )
    db.session.add(tax_return)
    db.session.commit()
    return tax_return


def test_api_balances_change_final_boxes_estimate_and_drawer_without_changing_sources(
    loss_app, loss_return
):
    client = loss_app.test_client()
    base = f"/api/tax-returns/{loss_return.id}"
    assert client.get(base + "/capital-loss-carryforwards").get_json() == []
    payload = [
        {"origin_income_year": 2015, "amount": "1000"},
        {"origin_income_year": 2024, "amount": "2000"},
    ]
    response = client.put(base + "/capital-loss-carryforwards", json=payload)
    assert response.status_code == 200
    assert response.get_json()[0]["amount"] == "1000.00"
    listed = client.get(base + "/capital-gain-statements").get_json()
    assert listed["aggregate"]["3VG"] == "5000"
    assert listed["aggregate"]["3VH"] == "0"
    assert listed["current_year_aggregate"]["3VG"] == "8000"
    assert listed["statements"][0]["reported"] == {"capital_result": "8000"}
    result = estimate_tax(loss_return.id)
    assert result["capital_gains"] == listed["capital_gains"]
    assert result["reference_fiscal_income"] == 5000
    assert result["net_taxes"] == 640
    assert result["net_social_taxes"] == 930
    assert estimate_tax(loss_return.id) == result
    assert client.get(base + "/capital-loss-carryforwards").get_json() == response.get_json()
    assert client.put(base + "/capital-loss-carryforwards", json=[]).status_code == 200
    assert estimate_tax(loss_return.id)["capital_gains"]["taxable_gain"] == 8000


@pytest.mark.parametrize(
    "payload",
    [
        None,
        {},
        [None],
        [{"origin_income_year": 2025, "amount": 10}],
        [{"origin_income_year": 2014, "amount": 10}],
        [{"origin_income_year": True, "amount": 10}],
        [{"origin_income_year": "2024", "amount": 10}],
        [{"origin_income_year": 2024, "amount": 10}, {"origin_income_year": 2024, "amount": 20}],
        [{"origin_income_year": 2024, "amount": -1}],
        [{"origin_income_year": 2024, "amount": "0.001"}],
        [{"origin_income_year": 2024, "amount": "NaN"}],
        [{"origin_income_year": 2024, "amount": 10, "extra": 1}],
        [{"origin_income_year": 2024, "amount": 10}] * 11,
    ],
)
def test_invalid_replacement_preserves_every_saved_opening(loss_app, loss_return, payload):
    client = loss_app.test_client()
    url = f"/api/tax-returns/{loss_return.id}/capital-loss-carryforwards"
    previous = client.put(url, json=[{"origin_income_year": 2024, "amount": 50}]).get_json()
    assert client.put(url, json=payload).status_code == 400
    assert client.get(url).get_json() == previous


def test_balances_work_without_statements_and_disabled_archived_groups_are_preserved(
    loss_app, loss_return
):
    client = loss_app.test_client()
    base = f"/api/tax-returns/{loss_return.id}"
    loss_return.capital_gain_statements.clear()
    loss_return.capital_loss_carryforwards.append(
        CapitalLossCarryforward(origin_income_year=2024, amount=1000)
    )
    db.session.commit()
    assert estimate_tax(loss_return.id)["capital_gains"]["remaining"] == 1000
    loss_return.has_stock_statements = False
    db.session.commit()
    assert estimate_tax(loss_return.id)["capital_gains"]["remaining"] == 0
    assert len(loss_return.capital_loss_carryforwards) == 1
    assert client.put(base + "/capital-loss-carryforwards", json=[]).status_code == 409
    loss_return.has_stock_statements = True
    loss_return.family.is_archived = True
    db.session.commit()
    assert client.get(base + "/capital-loss-carryforwards").status_code == 410
    assert client.put(base + "/capital-loss-carryforwards", json=[]).status_code == 410
    loss_return.family.is_archived = False
    loss_return.is_archived = True
    db.session.commit()
    assert client.get(base + "/capital-loss-carryforwards").status_code == 410
    assert client.get("/api/tax-returns/99999/capital-loss-carryforwards").status_code == 404
    db.session.delete(loss_return)
    db.session.commit()
    assert CapitalLossCarryforward.query.count() == 0


def test_failed_database_write_rolls_back_replacement(loss_app, loss_return, monkeypatch):
    logger = Mock()
    monkeypatch.setitem(loss_app.__dict__, "logger", logger)
    client = loss_app.test_client()
    url = f"/api/tax-returns/{loss_return.id}/capital-loss-carryforwards"
    previous = client.put(url, json=[{"origin_income_year": 2024, "amount": 500}]).get_json()

    def failed_commit():
        raise SQLAlchemyError("simulated write failure")

    monkeypatch.setattr(db.session, "commit", failed_commit)
    response = client.put(url, json=[{"origin_income_year": 2023, "amount": 900}])
    assert response.status_code == 500
    assert client.get(url).get_json() == previous
    logger.exception.assert_called_once()
