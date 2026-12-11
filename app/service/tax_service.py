from collections import defaultdict
from decimal import Decimal

from flask import current_app

from app import db
from app.family.models import TaxReturn
from easyfrenchtax import TaxField, TaxInfoFlag, TaxSimulator
from easyfrenchtax.donations import DONATION_BOXES, donation_rules
from easyfrenchtax.investment_income import DEFERRED_BOXES, INVESTMENT_BOXES, LIFE_SHARE
from easyfrenchtax.real_estate_fortune import calculate_real_estate_fortune
from easyfrenchtax.tax_simulator import tax_round, year_tax_parameters

from .stock_tax import aggregate


class TaxEstimationError(Exception):
    def __init__(self, message, status_code):
        super().__init__(message)
        self.status_code = status_code


def _prepare_tax_input(
    family,
    income_statements,
    donation_statements,
    ifu_statements,
    capital_gain_statements=(),
    *,
    filing_year,
):
    """Aggregate supported statement amounts without querying or creating forms."""
    amounts = defaultdict(Decimal)
    salary_fields = {
        "taxpayer1": TaxField.SALARY_1_1AJ,
        "taxpayer2": TaxField.SALARY_2_1BJ,
    }
    donation_fields = {box: TaxField(f"charity_donation_{box}") for box in DONATION_BOXES}
    ifu_fields = {
        "box_2tr": TaxField.FIXED_INCOME_INTERESTS_2TR,
        "box_2bh": TaxField.FIXED_INCOME_INTERESTS_ALREADY_TAXED_2BH,
        "box_2ck": TaxField.INTEREST_TAX_ALREADY_PAID_2CK,
        "box_2dc": TaxField.DIVIDENDS_2DC,
        "box_2ch": TaxField.LIFE_INSURANCE_2CH,
        "box_2dh": TaxField.LIFE_INSURANCE_2DH,
        "box_2yy": TaxField.LIFE_INSURANCE_2YY,
        "box_2zz": TaxField.LIFE_INSURANCE_2ZZ,
        "box_2df": TaxField.INCOME_ALREADY_SOCIALLY_TAXED_2DF,
    }

    for statement in income_statements:
        amounts[
            salary_fields[statement.taxpayer_role]
        ] += statement.known_employment_income or Decimal(0)
    for statement in donation_statements:
        box = donation_rules(filing_year).box(statement.donation_type, statement.payment_period)
        amounts[donation_fields[box]] += statement.amount or Decimal(0)
    for statement in ifu_statements:
        for attribute, field in ifu_fields.items():
            amounts[field] += getattr(statement, attribute) or Decimal(0)

    tax_input = {field: float(amount) for field, amount in amounts.items()}
    if capital_gain_statements:
        stock_fields = {
            "3VG": TaxField.CAPITAL_GAIN_3VG,
            "3VH": TaxField.CAPITAL_LOSS_3VH,
            "1TZ": TaxField.TAXABLE_ACQUISITION_GAIN_1TZ,
            "1UZ": TaxField.ACQUISITION_GAIN_REBATES_1UZ,
            "1WZ": TaxField.ACQUISITION_GAIN_50P_REBATES_1WZ,
            "1TT": TaxField.EXERCISE_GAIN_1_1TT,
            "1UT": TaxField.EXERCISE_GAIN_2_1UT,
        }
        stock_totals = aggregate(capital_gain_statements)
        tax_input.update({field: int(stock_totals[box]) for box, field in stock_fields.items()})
    tax_input[TaxField.MARRIED] = family.taxpayer2 is not None
    tax_input[TaxField.NB_CHILDREN] = len(family.children)
    for index, child in enumerate(family.children, start=1):
        tax_input[TaxField(f"child_{index}_birthyear")] = child.date_of_birth.year
    return tax_input


def _calculation_details(simulator):
    """Describe the simulator's scale and caps using its active year parameters."""
    state = simulator.state
    shares = state[TaxField.HOUSEHOLD_SHARES]
    taxable_income = max(float(state[TaxField.TAXABLE_INCOME]), 0)
    thresholds = [float(value * shares) for value in simulator.parameters.slices_thresholds]
    rates = [0, *simulator.parameters.slices_rates]
    brackets = []
    lower = 0
    scale_tax = 0
    for upper, rate in zip([*thresholds, None], rates, strict=True):
        income = (
            max(min(taxable_income, upper) - lower, 0)
            if upper is not None
            else max(taxable_income - lower, 0)
        )
        tax = income * rate
        scale_tax += tax
        brackets.append(
            {
                "lower_bound": lower,
                "upper_bound": upper,
                "rate": rate,
                "income": tax_round(income, 2),
                "tax": tax_round(tax, 2),
            }
        )
        lower = upper

    # The library's textual flag can be negative when donations exceed tax.
    # Use a nonnegative base so this meter never reports negative usage.
    tax_after_donations = max(
        state[TaxField.TAX_BEFORE_REDUCTIONS] - state[TaxField.CHARITY_REDUCTION_APPLIED], 0
    )
    advantages = (
        min(state[TaxField.SME_SUBSCRIPTION_REDUCTION], tax_after_donations)
        + state[TaxField.CHILDREN_DAYCARE_TAXCREDIT]
        + state[TaxField.HOME_SERVICES_TAXCREDIT]
    )

    return {
        "progressive_tax": {
            "taxable_income": taxable_income,
            "brackets": brackets,
            "scale_tax": tax_round(scale_tax),
        },
        "donation_buckets": simulator.donations["buckets"],
        "donation_summary": simulator.donations["summary"],
        "donation_carryforwards": simulator.donations["carryforwards"],
        "investments": simulator.investments,
        "capital_gains": simulator.capital_gains,
        "warnings": simulator.investments["warnings"],
        "fiscal_advantages": {
            "limit": 10000,
            "used": tax_round(min(advantages, 10000), 2),
            "excess": tax_round(max(advantages - 10000, 0), 2),
        },
    }


def estimate_tax(tax_return_id):
    """Estimate both taxes independently within the same annual return."""
    tax_return = db.session.get(TaxReturn, tax_return_id)
    if tax_return is None:
        raise TaxEstimationError("Tax return not found", 404)
    if tax_return.is_archived or tax_return.family.is_archived:
        raise TaxEstimationError("Tax return or family is archived", 410)
    result = {}
    try:
        result.update(_estimate_income_tax(tax_return))
        result["income_tax"] = {"status": "ready", "error": None}
    except Exception as error:
        # A calculation failure must not discard the other tax's valid result.
        message = (
            str(error)
            if isinstance(error, (TaxEstimationError, ValueError))
            else "Income-tax estimation failed. Check the income inputs and retry."
        )
        current_app.logger.exception("Income-tax estimation failed for return %s", tax_return_id)
        result["income_tax"] = {"status": "error", "error": message}
    if not tax_return.has_real_estate_fortune:
        result["real_estate_fortune"] = {"status": "disabled"}
    elif tax_return.real_estate_fortune is None:
        result["real_estate_fortune"] = {"status": "unprepared"}
    else:
        try:
            for donation in tax_return.real_estate_fortune.donations:
                if donation.amount and donation.income_donation and donation.income_donation.amount:
                    raise ValueError(
                        "A linked IFI donation is also allocated to income tax. Correct the duplicate allocation."
                    )
            result["real_estate_fortune"] = calculate_real_estate_fortune(
                tax_return.year, tax_return.real_estate_fortune.to_dict()
            )
        except Exception as error:
            message = (
                str(error)
                if isinstance(error, ValueError)
                else "IFI estimation failed. Check the IFI inputs and retry."
            )
            current_app.logger.exception("IFI estimation failed for return %s", tax_return_id)
            result["real_estate_fortune"] = {"status": "error", "error": message}
    return result


def _estimate_income_tax(tax_return):
    """Existing income-tax fields retain their successful response shape."""
    if tax_return.year not in year_tax_parameters:
        raise TaxEstimationError(
            f"Tax estimation is unavailable for filing year {tax_return.year}", 422
        )

    try:
        ifus = tax_return.ifu_statements if tax_return.has_investment_statements else []
        tax_input = _prepare_tax_input(
            tax_return.family,
            tax_return.income_statements if tax_return.has_income_statements else [],
            tax_return.donation_statements if tax_return.has_donation_statements else [],
            ifus,
            tax_return.capital_gain_statements if tax_return.has_stock_statements else [],
            filing_year=tax_return.year,
        )
        if tax_return.box_3vz is not None:
            tax_input[TaxField.PROPERTY_GAIN_3VZ] = float(tax_return.box_3vz)
        if tax_return.box_4ba is not None:
            tax_input[TaxField.REAL_RENTAL_PROFIT_4BA] = float(tax_return.box_4ba)
        balances = (
            {
                balance.origin_income_year: balance.amount
                for balance in tax_return.donation_carryforwards
            }
            if tax_return.has_donation_statements
            else {}
        )
        investment_statements = [
            {
                "id": statement.id,
                "title": statement.title,
                **{
                    box: getattr(statement, f"box_{box.lower()}")
                    for box in (*INVESTMENT_BOXES, *DEFERRED_BOXES)
                },
                LIFE_SHARE: statement.life_insurance_2bh_share,
            }
            for statement in ifus
        ]
        simulator = TaxSimulator(
            tax_return.year,
            tax_input,
            debug=False,
            donation_carryforwards=balances,
            investment_statements=investment_statements,
            capital_loss_carryforwards=(
                {
                    balance.origin_income_year: balance.amount
                    for balance in tax_return.capital_loss_carryforwards
                }
                if tax_return.has_stock_statements
                else {}
            ),
        )
    except ValueError as error:
        raise TaxEstimationError(str(error), 422) from error
    tax_result = simulator.state
    return {
        "tax_result": {field.value: value for field, value in tax_result.items()},
        "flags": {flag.value: value for flag, value in simulator.flags.items()},
        "net_taxes": float(tax_result[TaxField.NET_TAXES]),
        "net_social_taxes": float(tax_result[TaxField.NET_SOCIAL_TAXES]),
        "reference_fiscal_income": float(tax_result[TaxField.REFERENCE_FISCAL_INCOME]),
        "household_shares": float(tax_result[TaxField.HOUSEHOLD_SHARES]),
        "marginal_tax_rate": float(simulator.flags[TaxInfoFlag.MARGINAL_TAX_RATE].rstrip("%"))
        / 100,
        **_calculation_details(simulator),
    }
