"""Ordinary IFU income, filing years 2021–2027 (income years 2020–2026).

Rules and the official-calculator reference case are recorded in doc/investments.md.
Amounts already socially taxed are overlaps, never additional income. Resolve
those overlaps per IFU, but apply the life-insurance allowance per household.
"""

from decimal import ROUND_HALF_UP, Decimal

from .monetary import required_monetary_amount

INVESTMENT_BOXES = ("2TR", "2DC", "2CH", "2DH", "2YY", "2ZZ", "2BH", "2DF", "2CK")
DEFERRED_BOXES = ("2TT", "2CG")
LIFE_SHARE = "life_insurance_2bh_share"
ZERO = Decimal(0)


def _amount(value, label):
    value = ZERO if value is None or value == "" else value
    return required_monetary_amount(value, label, decimal_places=None, max_amount=None)


def _statement_warnings(values, identity, social_omitted):
    """Describe deferred inputs and any resulting omission, in source order."""
    warnings = []
    label = identity["statement_title"]
    for box in DEFERRED_BOXES:
        if values[box]:
            interest = box == "2TT"
            warnings.append(
                {
                    **identity,
                    "code": box,
                    "amount": float(values[box]),
                    "affected": ["income_tax", "reference_fiscal_income"]
                    if interest
                    else ["social_contributions"],
                    "message": f"{label}: {box} ({values[box]} €) is not supported. "
                    + (
                        "This income is excluded from income tax and RFR."
                        if interest
                        else "Already-paid social contributions in this box are not allocated."
                    ),
                }
            )
    if social_omitted:
        warnings.append(
            {
                **identity,
                "code": "unresolved_social_contributions",
                "amount": None,
                "affected": ["social_contributions"],
                "message": f"{label}: this IFU's social contribution component is omitted "
                "from the subtotal because deferred 2TT/2CG prevents a reliable allocation. "
                "Supported income tax, RFR and other statements remain included.",
            }
        )
    return warnings


def _statement_social_bases(values, raw_life_share, ordinary_rate, life_rate, label):
    """Resolve one IFU's overlaps, preserving Decimal bases until aggregation."""
    ordinary_gross = values["2TR"] + values["2DC"]
    flat_life = values["2ZZ"]
    gross_life = values["2CH"] + values["2YY"] + flat_life
    paid_pfu, paid_scale = values["2BH"], values["2DF"]
    supplied = raw_life_share not in (None, "")
    life_share = _amount(raw_life_share, "2BH life-insurance share") if supplied else None
    omit = bool((values["2CG"] and ordinary_gross + gross_life) or (values["2TT"] and paid_pfu))
    bases = {
        "omitted": omit,
        LIFE_SHARE: None,
        "ordinary_base": None,
        "life_insurance_base": None,
        "unallocated_base": ZERO,
    }
    if omit:
        return bases

    lower, upper = max(ZERO, paid_pfu - ordinary_gross), min(paid_pfu, flat_life)
    if lower > upper:
        raise ValueError(f"{label}: 2BH exceeds the supported 2TR, 2DC and 2ZZ income")
    if paid_scale > values["2CH"] + values["2YY"]:
        raise ValueError(f"{label}: 2DF exceeds the covered 2CH and 2YY income")
    if supplied and not lower <= life_share <= upper:
        raise ValueError(
            f"{label}: the 2BH life-insurance share must be between {lower} and {upper} €"
        )
    if life_share is None and lower == upper:
        life_share = lower
    if life_share is None and ordinary_rate != life_rate:
        raise ValueError(
            f"{label}: enter the part of 2BH relating to life insurance "
            "to calculate social contributions for this filing year"
        )
    if life_share is None:
        bases["unallocated_base"] = ordinary_gross + gross_life - paid_pfu - paid_scale
    else:
        bases.update(
            ordinary_base=ordinary_gross - (paid_pfu - life_share),
            life_insurance_base=gross_life - paid_scale - life_share,
            life_insurance_2bh_share=life_share,
        )
    return bases


def _household_income(totals, married):
    """Apply the allowance once, after all household IFUs have been totalled."""
    allowance = Decimal(9200 if married else 4600)
    ch_used = min(totals["2CH"], allowance)
    dh_used = min(totals["2DH"], allowance - ch_used)
    progressive = totals["2YY"] + totals["2CH"] - ch_used
    pfu = totals["2TR"] + totals["2DC"] + totals["2ZZ"]
    credit = (dh_used * Decimal("0.075")).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return {
        "totals": {box: float(value) for box, value in totals.items()},
        "progressive_income": float(progressive),
        "pfu_income": float(pfu),
        "rfr_income": float(progressive + pfu + totals["2DH"]),
        "life_insurance_credit": float(credit),
        "allowance": {
            "limit": float(allowance),
            "used_2ch": float(ch_used),
            "used_2dh": float(dh_used),
            "remaining": float(allowance - ch_used - dh_used),
        },
    }


def calculate_investments(filing_year, statements, *, married=False):
    """Return JSON-ready income/allowance/social details from tax-box mappings.

    Each mapping has box-code keys, optional id/title and LIFE_SHARE. An omitted
    life share differs from zero. Equal-rate ambiguous overlaps stay unallocated.
    Deferred codes produce warnings and, where necessary, omit only the affected
    statement's social component. Invalid fully supported statements raise ValueError.
    """
    totals = dict.fromkeys(INVESTMENT_BOXES, ZERO)
    social = dict.fromkeys(("ordinary_base", "life_insurance_base", "unallocated_base"), ZERO)
    warnings, social_statements = [], []
    ordinary_rate = Decimal("0.186") if filing_year >= 2026 else Decimal("0.172")
    life_rate = Decimal("0.172")
    active = False
    for statement in statements:
        values = {
            box: _amount(statement.get(box), box) for box in (*INVESTMENT_BOXES, *DEFERRED_BOXES)
        }
        active = active or any(values.values()) or statement.get(LIFE_SHARE) is not None
        for box in INVESTMENT_BOXES:
            totals[box] += values[box]
        identity = {
            "statement_id": statement.get("id"),
            "statement_title": statement.get("title") or "IFU",
        }
        bases = _statement_social_bases(
            values,
            statement.get(LIFE_SHARE),
            ordinary_rate,
            life_rate,
            identity["statement_title"],
        )
        for key in social:
            social[key] += bases[key] or ZERO
        warnings.extend(_statement_warnings(values, identity, bases["omitted"]))
        social_statements.append(
            {
                **identity,
                **{
                    key: float(value) if isinstance(value, Decimal) else value
                    for key, value in bases.items()
                },
            }
        )

    # Preserve the simulator's historic unknown-year fallback for empty returns,
    # but never apply guessed historical rates to active investment income.
    if filing_year not in range(2021, 2028) and active:
        raise ValueError(f"Investment estimation is unavailable for filing year {filing_year}")
    return {
        **_household_income(totals, married),
        "social": {
            **{key: float(value) for key, value in social.items()},
            "ordinary_rate": float(ordinary_rate),
            "life_insurance_rate": float(life_rate),
            "unallocated_rate": float(life_rate),
            "statements": social_statements,
        },
        "warnings": warnings,
    }
