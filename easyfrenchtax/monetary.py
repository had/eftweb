"""Monetary input validation shared by tax calculations and API adapters."""

from decimal import Decimal, InvalidOperation


def required_monetary_amount(value, field, *, decimal_places=2, max_amount=Decimal("10000000000")):
    """Parse a finite nonnegative Decimal, with optional storage constraints.

    The defaults match the application's Numeric(12, 2) inputs. Calculations may
    disable those limits to retain precision independently of database storage.
    """
    if value is None or value == "" or isinstance(value, bool):
        raise ValueError(f"{field} is required and must be a non-negative monetary amount")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError(f"{field} must be a non-negative monetary amount") from error
    if not amount.is_finite() or amount < 0:
        raise ValueError(f"{field} must be a finite non-negative monetary amount")
    if decimal_places is not None and amount.as_tuple().exponent < -decimal_places:
        raise ValueError(
            f"{field} must be a non-negative monetary amount with at most {decimal_places} decimals"
        )
    if max_amount is not None and amount >= max_amount:
        raise ValueError(f"{field} must be below {max_amount / Decimal(1000000000):g} billion EUR")
    return amount
