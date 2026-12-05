"""Donation fixtures use filing year = payment year + 1.

The 13,000 EUR / 50,000 EUR example is BOI-IR-RICI-250-30 (2026-07-06),
I-B § 35. Historical limits and period boundaries follow the DGFiP 2024/2026
simulator help and Article 30 of the 2024 finance law.
"""

from copy import deepcopy
from decimal import Decimal

import pytest

from easyfrenchtax import TaxField, TaxSimulator
from easyfrenchtax.donations import calculate_donations, donation_rules


def calculate(year=2026, amounts=None, income=50000, tax=50000, reports=None):
    return calculate_donations(year, amounts or {}, income, tax, reports)


def bucket(result, identity):
    return next(item for item in result["buckets"] if item["id"] == identity)


@pytest.mark.parametrize(
    ("year", "limit", "heritage"),
    [
        (2021, 1000, 0),
        (2022, 1000, 0),
        (2023, 1000, 0),
        (2024, 1000, 1000),
        (2025, 1000, 1000),
        (2026, 2000, 1000),
        (2027, 2000, 0),
    ],
)
def test_yearly_limits(year, limit, heritage):
    rules = donation_rules(year)
    assert rules.payment_year == year - 1
    assert (rules.aid_limit, rules.heritage_limit) == (limit, heritage)
    aid = bucket(calculate(year, {"7UD": 5000}), "aid_75")
    assert aid["eligible"] == (1000 if year == 2026 else limit)


def test_period_boundaries_and_default_to_earlier_period():
    rules = donation_rules(2026)
    for category, early, late in (
        ("people_in_need", "7UD", "7UQ"),
        ("european_people_in_need", "7VA", "7VM"),
    ):
        assert rules.box(category) == early
        assert rules.box(category, "before_change") == early
        assert rules.box(category, "from_change") == late
    assert donation_rules(2024).box("religious_heritage") == "7UF"
    assert donation_rules(2024).box("religious_heritage", "from_change") == "7UJ"
    for year in (2021, 2022, 2023, 2027):
        assert donation_rules(year).box("religious_heritage") == "7UF"
    for year in (2025, 2026):
        assert donation_rules(year).box("religious_heritage") == "7UJ"
    with pytest.raises(ValueError, match="period"):
        rules.box("public_interest", "from_change")


@pytest.mark.parametrize(
    ("early", "late", "expected"),
    [
        (1500, 100, 1100),
        (800, 1500, 2000),
        (2000, 0, 1000),
        (0, 2500, 2000),
    ],
)
def test_shared_aid_cap_and_double_ceiling(early, late, expected):
    result = calculate(
        amounts={"7UD": early / 2, "7VA": early / 2, "7UQ": late / 2, "7VM": late / 2}
    )
    aid = bucket(result, "aid_75")
    assert aid["eligible"] == expected
    assert aid["overflow"] == early + late - expected
    assert bucket(result, "general_66")["donated"] == aid["overflow"]


def test_heritage_cap_is_independent_and_overflow_combines_all_categories():
    result = calculate(
        amounts={"7UD": 1500, "7VA": 500, "7UJ": 2000, "7UF": 100, "7VC": 200, "7UH": 300}
    )
    assert bucket(result, "aid_75")["eligible"] == 1000
    assert bucket(result, "heritage_75")["eligible"] == 1000
    assert bucket(result, "general_66")["donated"] == 2600
    assert result["summary"]["potential_reduction"] == 3216


def test_bofip_published_2026_aid_example():
    # 13,000 EUR aid, 2,000 at 75%, 10,000 at 66%, 1,000 carried forward.
    result = calculate(2027, {"7UD": 13000})
    assert result["summary"]["potential_reduction"] == 8100
    assert result["carryforwards"][-1]["remaining"] == 1000


def test_political_excess_is_excluded_and_campaign_gifts_do_not_share_cap():
    result = calculate(amounts={"7UH": 16000, "7UF": 5000}, income=200000)
    assert bucket(result, "general_66")["donated"] == 20000
    assert result["summary"]["political_excluded"] == 1000
    assert result["summary"]["potential_reduction"] == 13200
    assert result["carryforwards"][-1]["remaining"] == 0


def test_carryforwards_are_oldest_first_preserve_origin_and_expire():
    reports = {2024: Decimal(1000), 2020: Decimal(1500)}
    original = deepcopy(reports)
    result = calculate(amounts={"7UF": 500}, income=5000, reports=reports)
    old, recent, current = result["carryforwards"]
    assert (old["consumed"], old["remaining"], old["expiring"]) == (1000, 0, 500)
    assert (recent["consumed"], recent["remaining"], recent["expires_after_income_year"]) == (
        0,
        1000,
        2029,
    )
    assert (current["origin_income_year"], current["remaining"]) == (2025, 500)
    assert reports == original
    assert result["summary"]["potential_reduction"] == 660


def test_prior_reports_consume_capacity_before_current_gifts():
    result = calculate(amounts={"7UF": 1000}, income=10000, reports={2020: 500, 2024: 1000})
    assert [r["consumed"] for r in result["carryforwards"]] == [500, 1000, 500]
    assert result["carryforwards"][-1]["remaining"] == 500


@pytest.mark.parametrize("income", [0, -100])
def test_no_income_capacity_and_unused_reduction_is_not_a_carryforward(income):
    result = calculate(amounts={"7UD": 1000, "7UF": 200}, income=income, tax=0)
    assert bucket(result, "general_66")["eligible"] == 0
    assert result["summary"]["unused_reduction"] == 750
    assert result["carryforwards"][-1]["remaining"] == 200


def test_insufficient_tax_does_not_retain_consumed_donation_base():
    result = calculate(amounts={"7UF": 1000}, tax=10)
    assert result["summary"] | {} == {
        "filing_year": 2026,
        "income_year": 2025,
        "potential_reduction": 660,
        "applied_reduction": 10,
        "unused_reduction": 650,
        "political_excluded": 0,
    }
    assert result["carryforwards"][-1]["remaining"] == 0


def test_aggregate_box_rounding_and_final_reduction_half_up():
    result = calculate(amounts={"7UD": Decimal("1.50"), "7UF": Decimal("100.50")})
    assert bucket(result, "aid_75")["eligible"] == 2
    assert bucket(result, "general_66")["eligible"] == 101
    assert result["summary"]["potential_reduction"] == 68  # 1.50 + 66.66


@pytest.mark.parametrize("reports", [{2019: 1}, {2025: 1}, {"2020": 1}, {True: 1}])
def test_invalid_report_origins(reports):
    with pytest.raises(ValueError, match="preceding five"):
        calculate(reports=reports)


@pytest.mark.parametrize("amount", [-1, "NaN", "Infinity", True])
def test_invalid_donation_amounts(amount):
    with pytest.raises(ValueError, match="nonnegative"):
        calculate(amounts={"7UF": amount})


def test_unknown_years_reject_donations_but_allow_donation_free_custom_calculations():
    with pytest.raises(ValueError, match="2098"):
        calculate(2098, {"7UF": 100})
    assert calculate(2098)["summary"]["potential_reduction"] == 0
    with pytest.raises(ValueError, match="only to filing year 2026"):
        calculate(2025, {"7VM": 100})


def test_reduction_never_offsets_flat_rate_income_or_social_tax():
    base = {
        TaxField.SALARY_1_1AJ: 20000,
        TaxField.FIXED_INCOME_INTERESTS_2TR: 10000,
        TaxField.CAPITAL_GAIN_3VG: 1000,
    }
    previous = TaxSimulator(2026, base)
    simulator = TaxSimulator(2026, {**base, TaxField.CHARITY_DONATION_7UD: 100000})
    assert simulator.state[TaxField.NET_TAXES] == 1408  # 1280 interest + 128 gain
    assert simulator.state[TaxField.NET_SOCIAL_TAXES] == previous.state[TaxField.NET_SOCIAL_TAXES]
    assert (
        simulator.state[TaxField.CHARITY_REDUCTION_APPLIED]
        == previous.state[TaxField.SIMPLE_TAX_RIGHT]
    )


def test_refundable_credits_still_apply_after_donations():
    simulator = TaxSimulator(
        2026,
        {
            TaxField.SALARY_1_1AJ: 20000,
            TaxField.CHARITY_DONATION_7UF: 10000,
            TaxField.HOME_SERVICES_7DB: 1000,
        },
    )
    assert simulator.state[TaxField.NET_TAXES] == -500
