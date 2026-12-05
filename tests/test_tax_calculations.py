"""Characterize the existing simulator before extracting calculation modules.

These expectations preserve implementation behavior, including current limits
and validation messages; they are not assertions about current tax legislation.
"""

import json
import re
from collections import defaultdict
from pathlib import Path

import pytest

from easyfrenchtax import TaxField, TaxInfoFlag, TaxSimulator, tax_simulator
from easyfrenchtax.tax_simulator import TaxParameters, year_tax_parameters


def simulator_for_method(values=None, **parameter_overrides):
    simulator = TaxSimulator.__new__(TaxSimulator)
    simulator.state = defaultdict(int, values or {})
    simulator.flags = {}
    simulator.debug = False
    simulator.parameters = TaxParameters(
        family_quotient_benefices_capping=10,
        slices_thresholds=[100, 200],
        slices_rates=[0.1, 0.2],
        fees_10p_deduction_ceiling=100,
        fees_10p_deduction_floor=0,
    )._replace(**parameter_overrides)
    return simulator


@pytest.mark.parametrize(
    ("income", "tax", "rate"),
    [
        (0, 0, 0),
        (100, 0, 0),
        (150, 5, 0.1),
        (200, 10, 0.1),
        (250, 20, 0.2),
    ],
)
def test_progressive_bracket_boundaries_and_top_rate(income, tax, rate):
    simulator = simulator_for_method({TaxField.TAXABLE_INCOME: income})
    result = simulator._compute_income_tax(1)
    assert type(result) is tuple
    assert result == (tax, rate)
    assert simulator.flags == {}
    assert dict(simulator.state) == {TaxField.TAXABLE_INCOME: income}


def test_fractional_shares_scale_custom_thresholds_without_rounding():
    simulator = simulator_for_method({TaxField.TAXABLE_INCOME: 300.25})
    assert simulator._compute_income_tax(1.5) == (15.05, 0.2)


@pytest.mark.parametrize(
    ("married", "shares", "cap", "tax", "additional"),
    [
        (False, 2, 10, 30, "tax += 10.0€"),
        (False, 2, 100, 20, None),
        (True, 3, 10, 10, None),
    ],
)
def test_family_quotient_cap_and_flag_presence(married, shares, cap, tax, additional):
    simulator = simulator_for_method(
        {
            TaxField.TAXABLE_INCOME: 400,
            TaxField.HOUSEHOLD_SHARES: shares,
            TaxField.MARRIED: married,
            TaxField.INVESTMENT_INCOME_TAX: 12.8,
        },
        family_quotient_benefices_capping=cap,
    )
    simulator.compute_tax_before_reductions()
    assert simulator.state[TaxField.SIMPLE_TAX_RIGHT] == tax
    assert simulator.state[TaxField.TAX_BEFORE_REDUCTIONS] == tax + 12.8
    assert simulator.flags[TaxInfoFlag.MARGINAL_TAX_RATE] == "10%"
    assert simulator.flags.get(TaxInfoFlag.FAMILY_QUOTIENT_CAPPING) == additional


def test_progressive_debug_trace_is_preserved(capsys):
    simulator = simulator_for_method({TaxField.TAXABLE_INCOME: 250})
    simulator.debug = True
    simulator._compute_income_tax(1)
    assert capsys.readouterr().out == (
        "Thresholds:  [100, 200]\nShares:  1\nAccounted for:  100\nIn bucket  0\n"
        "Bucket amount:  100\nBucket tax:  10.0\nTax now:  10.0\n"
        "We're in the last slice\nTotal tax before reductions:  20.0\n"
    )
    simulator.debug = False
    simulator._compute_income_tax(1)
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    ("values", "income", "carryover"),
    [
        ({}, 0, None),
        ({TaxField.SIMPLIFIED_RENTAL_INCOME_4BE: 15000}, 10500, None),
        (
            {
                TaxField.REAL_RENTAL_PROFIT_4BA: 3000,
                TaxField.PREVIOUS_RENTAL_INCOME_DEFICIT_4BD: 1000,
            },
            2000,
            None,
        ),
        (
            {
                TaxField.REAL_RENTAL_PROFIT_4BA: 3000,
                TaxField.PREVIOUS_RENTAL_INCOME_DEFICIT_4BD: 5000,
            },
            0,
            2000,
        ),
        (
            {
                TaxField.RENTAL_INCOME_GLOBAL_DEFICIT_4BC: 10700,
                TaxField.REAL_RENTAL_INCOME_DEFICIT_4BB: 2000,
                TaxField.PREVIOUS_RENTAL_INCOME_DEFICIT_4BD: 1000,
            },
            -10700,
            3000,
        ),
    ],
)
def test_rental_regimes_and_deficit_carryover(values, income, carryover):
    simulator = simulator_for_method(values)
    simulator.compute_rental_income()
    assert simulator.state[TaxField.RENTAL_INCOME_RESULT] == income
    assert simulator.state.get(TaxField.RENTAL_DEFICIT_CARRYOVER) == carryover
    expected = {} if carryover is None else {TaxInfoFlag.RENTAL_DEFICIT_CARRYOVER: f"{carryover}€"}
    assert simulator.flags == expected


@pytest.mark.parametrize(
    ("values", "message"),
    [
        (
            {TaxField.SIMPLIFIED_RENTAL_INCOME_4BE: 15001},
            "Simplified rental income reporting (4BE) cannot exceed 15'000€",
        ),
        (
            {TaxField.SIMPLIFIED_RENTAL_INCOME_4BE: 1, TaxField.REAL_RENTAL_PROFIT_4BA: 1},
            "The simplified rental income reporting (4BE) cannot be combined with the default rental income reporting (4BA 4BB 4BC)",
        ),
        (
            {TaxField.REAL_RENTAL_PROFIT_4BA: 1, TaxField.REAL_RENTAL_INCOME_DEFICIT_4BB: 1},
            "Rental profit reporting (4BA) cannot be combined with rental deficit reporting(4BB 4BC)",
        ),
        (
            {TaxField.RENTAL_INCOME_GLOBAL_DEFICIT_4BC: 10701},
            "Rental deficit for global deduction (4BC) cannot exceed 10'700€",
        ),
    ],
)
def test_rental_errors_preserve_type_and_message(values, message):
    simulator = simulator_for_method(values)
    with pytest.raises(Exception, match=re.escape(message)) as error:
        simulator.compute_rental_income()
    assert type(error.value) is Exception
    assert simulator.flags == {}
    assert TaxField.RENTAL_INCOME_RESULT not in simulator.state


@pytest.mark.parametrize(
    ("incomes", "taxable"), [((), 0), ((100,), 0), ((600,), 295), ((400, 400, 200), 500)]
)
def test_furnished_rental_minimum_rebate_and_multiple_taxpayers(incomes, taxable):
    fields = (
        TaxField.LMNP_MICRO_INCOME_1_5ND,
        TaxField.LMNP_MICRO_INCOME_2_5OD,
        TaxField.LMNP_MICRO_INCOME_3_5PD,
    )
    simulator = simulator_for_method(dict(zip(fields, incomes, strict=False)))
    simulator.compute_furnished_rentals()
    assert simulator.state[TaxField.TAXABLE_LMNP_INCOME] == taxable


def test_absent_daycare_fees_are_not_created():
    simulator = simulator_for_method()
    simulator.compute_tax_credits()
    assert TaxField.CHILDREN_DAYCARE_FEES_7GA not in simulator.state
    assert simulator.state[TaxField.CHILDREN_DAYCARE_TAXCREDIT] == 0
    assert simulator.flags == {
        TaxInfoFlag.CHILD_DAYCARE_CREDIT_CAPPING: "capped to 0€ (originally 0€)"
    }


def test_explicit_zero_daycare_fees_still_count_as_a_declared_child():
    simulator = simulator_for_method({TaxField.CHILDREN_DAYCARE_FEES_7GA: 0})
    with pytest.raises(
        Exception,
        match=re.escape(
            "You are declaring more children daycare fees (1) than you have children below 6y old (0)"
        ),
    ) as error:
        simulator.compute_tax_credits()
    assert type(error.value) is Exception
    assert simulator.flags == {}
    assert dict(simulator.state) == {
        TaxField.CHILDREN_DAYCARE_FEES_7GA: 0,
        TaxField.NB_CHILDREN_LT_6YO: 0,
    }


def test_daycare_caps_each_present_fee_in_declared_order():
    simulator = simulator_for_method(
        {
            TaxField.NB_CHILDREN_LT_6YO: 2,
            TaxField.CHILDREN_DAYCARE_FEES_7GA: 3000,
            TaxField.CHILDREN_DAYCARE_FEES_7GG: 1500,
        }
    )
    simulator.compute_tax_credits()
    assert simulator.state[TaxField.CHILDREN_DAYCARE_TAXCREDIT] == 1900
    assert (
        simulator.flags[TaxInfoFlag.CHILD_DAYCARE_CREDIT_CAPPING]
        == "capped to 3800€ (originally 4500€)"
    )
    assert TaxField.CHILDREN_DAYCARE_FEES_7GB not in simulator.state


@pytest.mark.parametrize(("children", "limit"), [(0, 12000), (1, 13500), (2, 15000), (4, 15000)])
def test_home_service_caps_and_conditional_flags(children, limit):
    simulator = simulator_for_method(
        {TaxField.NB_CHILDREN: children, TaxField.HOME_SERVICES_7DB: limit}
    )
    simulator.compute_tax_credits()
    assert simulator.state[TaxField.HOME_SERVICES_TAXCREDIT] == limit * 0.5
    assert TaxInfoFlag.HOME_SERVICES_CREDIT_CAPPING not in simulator.flags
    simulator.state[TaxField.HOME_SERVICES_7DB] += 1
    simulator.compute_tax_credits()
    assert (
        simulator.flags[TaxInfoFlag.HOME_SERVICES_CREDIT_CAPPING]
        == f"capped to {limit}€ (originally {limit + 1}€)"
    )


def test_complete_state_and_flags_match_original_simulator(monkeypatch):
    baseline = json.loads(
        (Path(__file__).parent / "fixtures/tax_simulator_baseline.json").read_text()
    )
    monkeypatch.setitem(year_tax_parameters, 2025, TaxParameters(**baseline["parameters"]))
    for case in baseline["cases"]:
        simulator = TaxSimulator(
            2025, {TaxField(key): value for key, value in case["inputs"].items()}
        )
        assert {key.value: value for key, value in simulator.state.items()} == case["state"], case[
            "name"
        ]
        assert {key.value: value for key, value in simulator.flags.items()} == case["flags"], case[
            "name"
        ]


def test_public_imports_and_unknown_year_fallback_remain_compatible():
    assert tax_simulator.TaxSimulator is TaxSimulator
    assert tax_simulator.TaxField is TaxField
    assert tax_simulator.TaxInfoFlag is TaxInfoFlag
    assert tax_simulator.year_tax_parameters is year_tax_parameters
    simulator = TaxSimulator(2099, {})
    assert simulator.parameters is year_tax_parameters[2022]
