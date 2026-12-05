"""Daycare and home-services credits using the simulator's existing limits."""

from collections.abc import Sequence
from typing import NamedTuple


class DaycareCreditResult(NamedTuple):
    credit: float
    capped_fees: float
    excess_fees: float


class HomeServicesCreditResult(NamedTuple):
    credit: float
    limit: float
    capped: bool


def calculate_daycare_credit(fees: Sequence[float], eligible_children: int) -> DaycareCreditResult:
    """Count only declared fee fields; explicitly declared zero fees still count.

    https://www.impots.gouv.fr/portail/particulier/questions/je-fais-garder-mon-jeune-enfant-lexterieur-du-domicile-que-puis-je-deduire
    """
    total_fees: float = 0
    fees_capped_out: float = 0
    for count, fee in enumerate(fees, start=1):
        if count > eligible_children:
            raise Exception(
                f"You are declaring more children daycare fees ({count}) "
                f"than you have children below 6y old ({eligible_children})"
            )
        total_fees += min(fee, 2300)
        fees_capped_out += max(fee - 2300, 0)
    return DaycareCreditResult(total_fees * 0.5, total_fees, fees_capped_out)


def calculate_home_services_credit(expenses: float, children: int) -> HomeServicesCreditResult:
    """Apply the existing household ceiling for services at home.

    https://www.impots.gouv.fr/portail/particulier/emploi-domicile
    """
    limit = min(12000 + 1500 * children, 15000)
    capped = expenses > limit
    capped_expenses = min(expenses, limit)
    return HomeServicesCreditResult(capped_expenses * 0.5, limit, capped)
