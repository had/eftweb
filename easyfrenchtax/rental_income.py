"""Existing unfurnished and micro furnished rental income calculations."""

from typing import NamedTuple


class RentalIncomeResult(NamedTuple):
    taxable_income: float
    deficit_carryover: float


def calculate_rental_income(
    simplified_income: float,
    net_profit: float,
    deficit: float,
    global_deficit: float,
    previous_deficit: float,
) -> RentalIncomeResult:
    """Calculate unfurnished rental income and the remaining rental deficit.

    Micro-foncier and the actual-income regime are mutually exclusive. In the
    latter, global-income deductions and future rental-income deficits are
    reported separately. Foreign rental income (4BK/4BL) remains unsupported.

    https://www.impots.gouv.fr/particulier/location-vide-de-meubles
    https://www.impots.gouv.fr/particulier/questions/je-mets-en-location-un-logement-vide-comment-declarer-les-loyers-percus
    """
    final_deficit_carryover: float
    if simplified_income:
        if net_profit or deficit or global_deficit or previous_deficit:
            raise Exception(
                "The simplified rental income reporting (4BE) cannot be combined with the default "
                "rental income reporting (4BA 4BB 4BC)"
            )
        if simplified_income > 15000:
            raise Exception("Simplified rental income reporting (4BE) cannot exceed 15'000€")
        final_net_profit = simplified_income * 0.7
        final_deficit_carryover = 0
    elif net_profit:
        if deficit or global_deficit:
            raise Exception(
                "Rental profit reporting (4BA) cannot be combined with rental deficit reporting(4BB 4BC)"
            )
        final_net_profit = max(net_profit - previous_deficit, 0)
        final_deficit_carryover = max(0, previous_deficit - net_profit)
    else:
        if global_deficit > 10700:
            raise Exception("Rental deficit for global deduction (4BC) cannot exceed 10'700€")
        final_net_profit = -global_deficit
        final_deficit_carryover = deficit + previous_deficit
    return RentalIncomeResult(final_net_profit, final_deficit_carryover)


def calculate_furnished_rental_income(income: float) -> float:
    """Apply the existing micro LMNP rebate, including its 305 EUR minimum.

    Furnished rentals are commercial income (BIC), unlike unfurnished rentals.
    https://www.impots.gouv.fr/sites/default/files/media/1_metier/1_particulier/EV/1_declarer/141_autres_revenus/eco-collabo-fiscal-logement-meuble.pdf
    """
    incomes_rebate = max(income * 0.5, 305)
    return max(income - incomes_rebate, 0)
