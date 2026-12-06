"""Securities losses, indexed by filing year (income year + 1).

Current losses precede the oldest eligible prior losses; a loss is usable in
the following ten income years. Sources and worked cases: doc/capital-losses.md.
"""

from collections.abc import Mapping
from decimal import Decimal

from .monetary import required_monetary_amount

ZERO = Decimal(0)


def validate_loss_balances(filing_year, balances):
    """Validate and copy manually entered openings without rounding or mutation."""
    if filing_year not in range(2021, 2028):
        raise ValueError(f"Securities loss estimation is unavailable for filing year {filing_year}")
    if not isinstance(balances, Mapping):
        raise ValueError("Provide loss balances by original income year")
    income_year = filing_year - 1
    result = {}
    for origin, value in balances.items():
        if type(origin) is not int or not income_year - 10 <= origin < income_year:
            raise ValueError("Loss origins must be one of the preceding ten income years")
        result[origin] = required_monetary_amount(value, "Opening securities loss")
    return result


def calculate_capital_gains(filing_year, gains=0, losses=0, opening_balances=None):
    """Net current gains/losses, then consume eligible openings oldest first.

    Inputs are current-year amounts BEFORE prior-loss deductions. Raw simulator
    inputs remain unchanged; declaration_boxes holds the final 3VG/current 3VH.
    Empty unknown-year returns retain the simulator's historic fallback behavior.
    """
    gains = required_monetary_amount(
        gains, "Current securities gain", decimal_places=None, max_amount=None
    )
    losses = required_monetary_amount(
        losses, "Current securities loss", decimal_places=None, max_amount=None
    )
    balances = {} if opening_balances is None else opening_balances
    if gains or losses or balances:
        balances = validate_loss_balances(filing_year, balances)
    elif not isinstance(balances, Mapping):
        raise ValueError("Provide loss balances by original income year")
    income_year = filing_year - 1
    current_gain, current_loss = max(gains - losses, ZERO), max(losses - gains, ZERO)
    taxable = current_gain
    rows = []
    for origin, opening in sorted(balances.items()):
        consumed = min(opening, taxable)
        taxable -= consumed
        unused = opening - consumed
        expiring = unused if origin + 10 == income_year else ZERO
        rows.append(
            {
                "origin_income_year": origin,
                "final_income_year": origin + 10,
                "opening": opening,
                "generated": ZERO,
                "consumed": consumed,
                "remaining": unused - expiring,
                "expiring": expiring,
            }
        )
    if current_loss:
        rows.append(
            {
                "origin_income_year": income_year,
                "final_income_year": income_year + 10,
                "opening": ZERO,
                "generated": current_loss,
                "consumed": ZERO,
                "remaining": current_loss,
                "expiring": ZERO,
            }
        )
    return {
        "income_year": income_year,
        "current_year_gain": float(current_gain),
        "current_year_loss": float(current_loss),
        "taxable_gain": float(taxable),
        "used": float(current_gain - taxable),
        "remaining": float(sum((row["remaining"] for row in rows), ZERO)),
        "expiring": float(sum((row["expiring"] for row in rows), ZERO)),
        "declaration_boxes": {"3VG": float(taxable), "3VH": float(current_loss)},
        "social_rate": 0.186 if filing_year >= 2026 else 0.172,
        "carryforwards": [
            {
                key: float(value) if isinstance(value, Decimal) else value
                for key, value in row.items()
            }
            for row in rows
        ],
        "closing_balances": [
            {"origin_income_year": row["origin_income_year"], "amount": float(row["remaining"])}
            for row in rows
            if row["remaining"] > 0
        ],
    }
