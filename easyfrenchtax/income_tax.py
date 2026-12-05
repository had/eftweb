"""Progressive income tax and family-quotient capping calculations.

Results are unrounded; the simulator owns rounding, state and explanatory flags.
"""

from collections.abc import Callable, Sequence
from typing import NamedTuple


class IncomeTaxResult(NamedTuple):
    tax: float
    marginal_tax_rate: float


class FamilyQuotientResult(NamedTuple):
    tax: float
    benefit: float
    limit: float
    additional_tax: float | None


def _no_trace(*args):
    pass


def calculate_income_tax(
    taxable_income: float,
    household_shares: float,
    slices_thresholds: Sequence[float],
    slices_rates: Sequence[float],
    *,
    trace: Callable[..., None] = _no_trace,
) -> IncomeTaxResult:
    """Apply the existing scale, preserving bracket arithmetic and debug traces.

    https://www.service-public.fr/particuliers/vosdroits/F1419
    """
    thresholds = [t * household_shares for t in slices_thresholds]
    trace("Thresholds: ", thresholds)
    trace("Shares: ", household_shares)
    tax: float = 0
    income_accounted_for = thresholds[0]
    bucket_n = 0
    marginal_tax_rate: float = 0
    while (taxable_income > income_accounted_for) and (bucket_n < len(thresholds) - 1):
        trace("Accounted for: ", income_accounted_for)
        trace("In bucket ", bucket_n)
        bucket_amount = thresholds[bucket_n + 1] - thresholds[bucket_n]
        trace("Bucket amount: ", bucket_amount)
        bucket_tax = slices_rates[bucket_n] * min(
            bucket_amount, taxable_income - income_accounted_for
        )
        marginal_tax_rate = slices_rates[bucket_n]
        trace("Bucket tax: ", bucket_tax)
        tax += bucket_tax
        trace("Tax now: ", tax)
        income_accounted_for = thresholds[bucket_n + 1]
        bucket_n += 1
    if taxable_income > income_accounted_for:
        trace("We're in the last slice")
        tax += slices_rates[-1] * (taxable_income - income_accounted_for)
        marginal_tax_rate = slices_rates[-1]
    trace("Total tax before reductions: ", tax)
    return IncomeTaxResult(tax, marginal_tax_rate)


def cap_family_quotient(
    tax_with_family_quotient: float,
    tax_without_family_quotient: float,
    household_shares: float,
    shares_without_family_quotient: float,
    cap_per_half_share: float,
    *,
    trace: Callable[..., None] = _no_trace,
) -> FamilyQuotientResult:
    """Cap the benefit of additional half-shares, without rounding.

    https://www.economie.gouv.fr/particuliers/quotient-familial
    """
    benefit = tax_without_family_quotient - tax_with_family_quotient
    limit = cap_per_half_share * ((household_shares - shares_without_family_quotient) * 2)
    trace("Family quotient benefices: ", benefit, "  ;  Capped to: ", limit)
    if benefit > limit:
        return FamilyQuotientResult(
            tax_without_family_quotient - limit, benefit, limit, benefit - limit
        )
    return FamilyQuotientResult(tax_with_family_quotient, benefit, limit, None)
