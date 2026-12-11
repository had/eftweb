"""Investment rules, IFU wiring and the official 2026 calculator reference case."""

from decimal import Decimal

import pytest

from app import create_app, db
from app.api.api_routes import ifu_statement_from_payload
from app.family.models import Family, IfuStatement, TaxReturn
from app.service.tax_service import estimate_tax
from app.stocks import models as stock_models  # noqa: F401
from easyfrenchtax import TaxField, TaxSimulator
from easyfrenchtax.investment_income import LIFE_SHARE, calculate_investments


@pytest.mark.parametrize("value", [Decimal("100.001"), Decimal("10000000000")])
def test_calculations_retain_precision_independent_of_api_storage_limits(value):
    result = calculate_investments(2026, [{"2TR": value}])
    assert result["pfu_income"] == float(value)
    with pytest.raises(ValueError, match="box_2tr"):
        ifu_statement_from_payload({"title": "Bank", "box_2tr": value})


def test_allocation_requires_a_tax_box_but_explicit_zero_counts():
    with pytest.raises(ValueError, match="Enter at least one IFU amount"):
        ifu_statement_from_payload({"title": "Helper only", LIFE_SHARE: 0})
    statement = ifu_statement_from_payload({"title": "Bank", "box_2tr": 0, LIFE_SHARE: 0})
    assert statement.box_2tr == statement.life_insurance_2bh_share == Decimal(0)


@pytest.mark.parametrize("year", range(2021, 2028))
@pytest.mark.parametrize(
    "ch,dh,progressive,credit,rfr",
    [
        (3000, 4000, 0, 120, 4000),
        (6000, 4000, 1400, 0, 5400),
        (0, 4600, 0, 345, 4600),
        (4600, 4000, 0, 0, 4000),
        (4599, 4000, 0, 0, 4000),  # €0.075 credit rounds to €0.
    ],
)
def test_allowance_priority_and_rfr(year, ch, dh, progressive, credit, rfr):
    result = calculate_investments(year, [{"2CH": ch, "2DH": dh, "2DF": ch}])
    assert result["progressive_income"] == progressive
    assert result["life_insurance_credit"] == credit
    assert result["rfr_income"] == rfr
    assert result["social"]["life_insurance_base"] == 0


def test_joint_allowance_is_shared_across_statements():
    result = calculate_investments(
        2026,
        [
            {"2DH": 6000},
            {"2CH": 1000, "2DH": 6000},
        ],
        married=True,
    )
    assert result["allowance"] == {
        "limit": 9200,
        "used_2ch": 1000,
        "used_2dh": 8200,
        "remaining": 0,
    }
    assert result["life_insurance_credit"] == 615
    assert result["social"]["life_insurance_base"] == 1000


@pytest.mark.parametrize("year", range(2021, 2028))
def test_mandatory_progressive_and_pfu_bases(year):
    result = calculate_investments(
        year, [{"2CH": 5000, "2YY": 700, "2DC": 1000, "2ZZ": 2000, "2TR": 300}]
    )
    assert result["progressive_income"] == 1100
    assert result["pfu_income"] == 3300  # No 40% dividend allowance.
    assert result["rfr_income"] == 4400
    assert result["social"]["ordinary_base"] == 1300
    assert result["social"]["life_insurance_base"] == 7700  # Gross, before allowance.
    assert result["social"]["ordinary_rate"] == (0.186 if year >= 2026 else 0.172)
    assert result["social"]["life_insurance_rate"] == 0.172


def test_mixed_ifu_requires_allocation_only_when_rates_differ():
    statement = {"2TR": 1000, "2ZZ": 1000, "2BH": 1000}
    result = calculate_investments(2025, [statement])
    assert result["social"]["unallocated_base"] == 1000
    assert result["social"]["statements"][0][LIFE_SHARE] is None
    assert LIFE_SHARE not in statement  # Does not mutate source data.
    with pytest.raises(ValueError, match="enter the part of 2BH"):
        calculate_investments(2026, [statement])
    for share, ordinary, life in ((0, 0, 1000), (1000, 1000, 0), (250, 250, 750)):
        result = calculate_investments(2026, [{**statement, LIFE_SHARE: share}])
        assert result["social"]["ordinary_base"] == ordinary
        assert result["social"]["life_insurance_base"] == life


@pytest.mark.parametrize(
    "values,ordinary,life",
    [
        ({"2TR": 1000, "2BH": 300}, 700, 0),
        ({"2ZZ": 1000, "2BH": 300}, 0, 700),
        ({"2TR": 1000, "2ZZ": 1000, "2BH": 2000}, 0, 0),
        ({"2CH": 3000, "2YY": 1000, "2DF": 2500}, 0, 1500),
        ({"2DH": 10000}, 0, 0),
    ],
)
def test_unambiguous_social_overlaps(values, ordinary, life):
    result = calculate_investments(2026, [values])
    assert result["social"]["ordinary_base"] == ordinary
    assert result["social"]["life_insurance_base"] == life


@pytest.mark.parametrize(
    "values,message",
    [
        ({"2TR": 100, "2BH": 101}, "2BH exceeds"),
        ({"2CH": 100, "2DF": 101}, "2DF exceeds"),
        ({"2TR": 100, "2ZZ": 100, "2BH": 100, LIFE_SHARE: 101}, "share must be between"),
        ({"2TR": -1}, "non-negative"),
        ({"2ZZ": float("inf")}, "finite"),
        ({"2DF": True}, "monetary"),
    ],
)
def test_invalid_supported_statements(values, message):
    with pytest.raises(ValueError, match=message):
        calculate_investments(2026, [values])


def test_statement_markers_cannot_offset_another_statement():
    with pytest.raises(ValueError, match="2BH exceeds"):
        calculate_investments(2026, [{"2TR": 1000}, {"2BH": 1000}])


@pytest.mark.parametrize("deferred", ["2CG", "2TT"])
def test_deferred_inputs_keep_known_income_and_omit_only_uncertain_social_component(deferred):
    result = calculate_investments(
        2026,
        [
            {"id": 7, "title": "Mixed bank", "2TR": 100, "2BH": 300, deferred: 500},
            {"id": 8, "title": "Other bank", "2TR": 1000},
        ],
    )
    assert result["pfu_income"] == result["rfr_income"] == 1100
    assert result["social"]["ordinary_base"] == 1000
    assert result["social"]["statements"][0]["omitted"] is True
    assert [warning["code"] for warning in result["warnings"]] == [
        deferred,
        "unresolved_social_contributions",
    ]
    assert all(warning["statement_id"] == 7 for warning in result["warnings"])


def test_deferred_interest_without_overlaps_keeps_known_social_base():
    result = calculate_investments(2026, [{"2TT": 500, "2TR": 1000}])
    assert result["social"]["ordinary_base"] == 1000
    assert len(result["warnings"]) == 1


def test_unknown_year_never_uses_fallback_investment_rates():
    with pytest.raises(ValueError, match="2099"):
        TaxSimulator(2099, {TaxField.DIVIDENDS_2DC: 1000})
    assert TaxSimulator(2099, {}).investments["pfu_income"] == 0


def test_official_2026_reference_and_zero_salary_deduction():
    # impots.gouv.fr complete calculator, checked 2026-12-06. Single, birth 1980,
    # 2CH=3000, 2DH=4000, 2DF=3000; every other amount blank, no 2OP.
    sim = TaxSimulator(
        2026,
        {
            TaxField.LIFE_INSURANCE_2CH: 3000,
            TaxField.LIFE_INSURANCE_2DH: 4000,
            TaxField.INCOME_ALREADY_SOCIALLY_TAXED_2DF: 3000,
        },
    )
    assert sim.state[TaxField.TAXABLE_INCOME] == 0
    assert sim.state[TaxField.REFERENCE_FISCAL_INCOME] == 4000
    assert sim.state[TaxField.NET_TAXES] == -120
    assert sim.state[TaxField.NET_SOCIAL_TAXES] == 0
    assert sim.state[TaxField.DEDUCTION_10P_1] == 0


def test_refundable_credits_are_not_limited_by_tax_or_advantage_ceiling():
    sim = TaxSimulator(
        2025,
        {
            TaxField.MARRIED: True,
            TaxField.LIFE_INSURANCE_2DH: 20000,
            TaxField.INTEREST_TAX_ALREADY_PAID_2CK: 12000,
        },
    )
    assert sim.state[TaxField.NET_TAXES] == -12690


@pytest.mark.parametrize("year,expected", [(2025, 172), (2026, 186), (2027, 186)])
def test_only_ordinary_investment_social_rate_changes(year, expected):
    ordinary = TaxSimulator(year, {TaxField.DIVIDENDS_2DC: 1000})
    life = TaxSimulator(year, {TaxField.LIFE_INSURANCE_2ZZ: 1000})
    unrelated = TaxSimulator(
        year,
        {
            TaxField.REAL_RENTAL_PROFIT_4BA: 1000,
            TaxField.TAXABLE_ACQUISITION_GAIN_1TZ: 1000,
        },
    )
    assert ordinary.state[TaxField.NET_SOCIAL_TAXES] == expected
    assert life.state[TaxField.NET_SOCIAL_TAXES] == 172
    assert unrelated.state[TaxField.NET_SOCIAL_TAXES] == 344


@pytest.fixture()
def investment_app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


def test_api_can_save_missing_allocation_then_resolve_estimate(investment_app):
    tax_return = TaxReturn(family=Family(), year=2026, has_investment_statements=True)
    db.session.add(tax_return)
    db.session.commit()
    client = investment_app.test_client()
    url = f"/api/tax-returns/{tax_return.id}"
    payload = {"title": "Mixed IFU", "box_2tr": "1000", "box_2zz": "1000", "box_2bh": "1000"}
    response = client.post(f"{url}/ifu-statements", json=payload)
    assert response.status_code == 201
    statement_id = response.get_json()["id"]
    assert response.get_json()[LIFE_SHARE] is None
    incomplete = client.get(f"{url}/estimation")
    assert incomplete.status_code == 200
    assert incomplete.json["income_tax"]["status"] == "error"
    assert "life insurance" in incomplete.json["income_tax"]["error"]
    assert "net_taxes" not in incomplete.json
    for share, social in (("0.00", 172), ("1000", 186)):
        response = client.put(
            f"/api/ifu-statements/{statement_id}", json={**payload, LIFE_SHARE: share}
        )
        assert response.status_code == 200
        result = client.get(f"{url}/estimation").get_json()
        assert result["net_social_taxes"] == social
        assert result["net_taxes"] == 256
        assert result["reference_fiscal_income"] == 2000
    assert (
        client.put(
            f"/api/ifu-statements/{statement_id}", json={**payload, LIFE_SHARE: -1}
        ).status_code
        == 400
    )
    assert (
        client.put(
            f"/api/ifu-statements/{statement_id}", json={**payload, LIFE_SHARE: "1.001"}
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"{url}/ifu-statements", json={"title": "Helper only", LIFE_SHARE: 0}
        ).status_code
        == 400
    )


def test_api_life_income_and_warnings_are_disabled_and_preserved(investment_app):
    tax_return = TaxReturn(family=Family(), year=2026, has_investment_statements=True)
    db.session.add(tax_return)
    db.session.commit()
    client = investment_app.test_client()
    url = f"/api/tax-returns/{tax_return.id}"
    created = client.post(
        f"{url}/ifu-statements",
        json={"title": "Life insurer", "box_2ch": 3000, "box_2dh": 4000, "box_2df": 3000},
    ).get_json()
    assert created["box_2ch"] == "3000.00"
    result = client.get(f"{url}/estimation").get_json()
    assert result["net_taxes"] == -120
    assert result["reference_fiscal_income"] == 4000
    tax_return.ifu_statements.append(IfuStatement(title="Deferred", box_2tt=Decimal("500")))
    db.session.commit()
    assert estimate_tax(tax_return.id)["warnings"][0]["code"] == "2TT"
    tax_return.has_investment_statements = False
    db.session.commit()
    result = estimate_tax(tax_return.id)
    assert result["warnings"] == []
    assert result["net_taxes"] == result["reference_fiscal_income"] == 0
    assert len(tax_return.ifu_statements) == 2
    assert client.get(f"{url}/ifu-statements").get_json()[0]["box_2ch"] == "3000.00"
    tax_return.family.is_archived = True
    db.session.commit()
    assert client.get(f"{url}/estimation").status_code == 410
    assert (
        client.put(
            f"/api/ifu-statements/{created['id']}", json={"title": "No", "box_2ch": 1}
        ).status_code
        == 410
    )
