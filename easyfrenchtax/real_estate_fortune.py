"""IFI for directly held property, indexed by declaration year.

CGI 977 (scale unchanged since 2018), 978 (donations), 974 (debt):
https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000036385041
https://bofip.impots.gouv.fr/bofip/11334-PGP.html
https://bofip.impots.gouv.fr/bofip/11364-PGP.html

2027 is a projection of the 2026 rules. No income-based plafonnement or foreign
tax credit is calculated. Special loan eligibility is an explicit reviewed input.
"""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .monetary import required_monetary_amount

IFI_YEARS = {year: {"provisional": year == 2027} for year in range(2021, 2028)}
# Published 2042-IFI forms, page 2 (annexes 2/4 provide property/debt details).
IFI_FORMS = {
    2021: "https://www.impots.gouv.fr/www2/fichiers/documentation/brochure/ir_2021/pdf_som/2042-IFI.pdf",
    2022: "https://www.impots.gouv.fr/www2/fichiers/documentation/brochure/ir_2022/pdf_som/2042-IFI.pdf",
    2023: "https://www.impots.gouv.fr/sites/default/files/formulaires/2042-ifi/2023/2042-ifi_4314.pdf",
    2024: "https://www.impots.gouv.fr/sites/default/files/formulaires/2042-ifi/2024/2042-ifi_4758.pdf",
    2025: "https://www.impots.gouv.fr/sites/default/files/media/3_Documentation/brochures/ir/ir_2025/pdf_som/2042-IFI.pdf",
    2026: "https://www.impots.gouv.fr/sites/default/files/formulaires/2042-ifi/2026/2042-ifi_5478.pdf",
}
IFI_BOX_LABELS = {
    "9AA": "Principal home after the 30% allowance · annexe 2",
    "9AB": "Other directly owned buildings · annexe 2",
    "9BB": "Other directly owned unbuilt property · annexe 2",
    "9GF": "Deductible debt for works, after applicable limits · annexe 4",
    "9GH": "Other deductible debt, after applicable limits · annexe 4",
    "9NC": "Eligible donations to organisations established in France · amount donated",
    "9NG": "Eligible donations to organisations in another eligible European state · amount donated",
}
BRACKETS = (
    (800000, "0"),
    (1300000, ".005"),
    (2570000, ".007"),
    (5000000, ".01"),
    (10000000, ".0125"),
    (None, ".015"),
)
LIMITATIONS = [
    "Estimate before income-based IFI plafonnement and foreign IFI credits.",
    "Directly held taxable property only; indirect holdings, usufruct and special exemptions are excluded.",
    "Special-loan and related-party debt eligibility must be adjusted manually. Theoretical IFI debt is not calculated automatically.",
]


def money(value):
    return required_monetary_amount(value, "IFI amount", max_amount=Decimal("1000000000000"))


def rounded(value):
    """Declaration amounts and tax are rounded to the nearest euro (CGI 1724)."""
    return value.quantize(Decimal(1), rounding=ROUND_HALF_UP)


def amount(value):
    return format(value, ".2f")


def declaration_fields(year, declaration, liable, assets, debts, donations, window_verified):
    """Only publish known box classifications; never guess land/recipient location."""
    if year not in IFI_FORMS:
        return {
            "status": "unpublished",
            "fields": [],
            "notes": [
                f"IFI box labels for {year} await publication. The IFI tab shows provisional totals."
            ],
        }
    if not liable:
        return {
            "status": "not_required",
            "fields": [],
            "source_url": IFI_FORMS[year],
            "notes": [
                "The saved, supported IFI inputs do not exceed the €1.3 million filing threshold."
            ],
        }
    notes = []
    missing_assets = [
        row["name"]
        for row in declaration.get("assets", [])
        if not row["is_principal_home"] and not row.get("property_kind") and money(row["value"])
    ]
    missing_donations = [
        row["recipient"]
        for row in declaration.get("donations", [])
        if not row.get("recipient_location") and money(row["amount"])
    ]
    if missing_assets:
        notes.append(
            "Choose a property type in the IFI tab for: " + ", ".join(missing_assets) + "."
        )
    if missing_donations:
        notes.append(
            "Choose the recipient location in the IFI tab for: "
            + ", ".join(missing_donations)
            + "."
        )
    if (
        any(money(row["amount"]) for row in declaration.get("donations", []))
        and not window_verified
    ):
        notes.append(
            "Verify the applicable donation filing deadlines in the IFI tab before copying donation boxes."
        )
    incomplete = bool(notes)
    if incomplete:
        notes.insert(
            0,
            "IFI filing fields are incomplete. Resolve the items below before copying the totals.",
        )
    values = {**assets, **debts}
    if window_verified:
        values.update({"9NC": donations["france"], "9NG": donations["europe"]})
    fields = [
        {
            "code": "0IF",
            "label": "Tick to attach the 2042-IFI declaration to your income-tax return",
            "checked": True,
        }
    ]
    fields += [
        {"code": code, "label": label, "amount": amount(rounded(values.get(code, Decimal(0))))}
        for code, label in IFI_BOX_LABELS.items()
        if rounded(values.get(code, Decimal(0))) > 0
    ]
    notes += [
        "Complete property details in annexe 2 and debt details in annexe 4. Online, their totals populate the corresponding boxes automatically.",
        "9GH contains the entered eligible other debts only; theoretical IFI debt is not calculated automatically. Review it using the official worksheet.",
        "Donation boxes contain payments allocated to IFI, not the 75% tax reduction. Plafonnement, foreign tax credits and special situations require separate review.",
    ]
    return {
        "status": "incomplete" if incomplete else "ready",
        "fields": fields,
        "notes": notes,
        "source_url": IFI_FORMS[year],
    }


def calculate_real_estate_fortune(year, declaration):
    if type(year) is not int or year not in IFI_YEARS:
        raise ValueError(f"IFI estimation is unavailable for declaration year {year}")
    if declaration.get("reviewed") is not True:
        raise ValueError("Review the January 1 property values, debt and IFI donation allocations")
    assets = declaration.get("assets", [])
    if len({item["id"] for item in assets}) != len(assets):
        raise ValueError("Duplicate IFI property identifiers")
    if sum(item["is_principal_home"] for item in assets) > 1:
        raise ValueError("Only one property may receive the principal-home allowance")
    property_values = {}
    asset_totals = {code: Decimal(0) for code in ("9AA", "9AB", "9BB", "unknown")}
    for item in assets:
        value = money(item["value"])
        taxable = value * (Decimal(".7") if item["is_principal_home"] else 1)
        property_values[item["id"]] = (taxable, item["is_principal_home"])
        kind = item.get("property_kind")
        if kind not in (None, "built", "unbuilt") or (
            kind == "unbuilt" and item["is_principal_home"]
        ):
            raise ValueError(
                "Select a valid IFI property type; a principal home must be built property"
            )
        code = (
            "9AA"
            if item["is_principal_home"]
            else {"built": "9AB", "unbuilt": "9BB"}.get(kind, "unknown")
        )
        asset_totals[code] += taxable

    outstanding = Decimal(0)
    per_property = {key: {"9GF": Decimal(0), "9GH": Decimal(0)} for key in property_values}
    for debt in declaration.get("debts", []):
        balance, deduction = money(debt["outstanding_amount"]), money(debt["eligible_amount"])
        if deduction > balance:
            raise ValueError("Eligible debt cannot exceed its January 1 outstanding amount")
        if debt["asset_id"] not in property_values:
            raise ValueError("Each debt must refer to a property in this declaration")
        outstanding += balance
        per_property[debt["asset_id"]][
            "9GF" if debt.get("category") == "works" else "9GH"
        ] += deduction
    debt_totals = {"9GF": Decimal(0), "9GH": Decimal(0)}
    for key, categories in per_property.items():
        taxable, principal = property_values[key]
        # Principal-home debt is not reduced by 30%, but is capped at its taxable value.
        deduction = sum(categories.values())
        factor = min(deduction, taxable) / deduction if principal and deduction else Decimal(1)
        for code, total in categories.items():
            debt_totals[code] += total * factor
    asset_totals = {code: rounded(total) for code, total in asset_totals.items()}
    debt_totals = {code: rounded(total) for code, total in debt_totals.items()}
    gross = sum(asset_totals.values())
    eligible = sum(debt_totals.values())
    allowed = eligible
    exception = declaration.get("debt_limit_exception_reason", "").strip()
    if gross > 5000000 and eligible > gross * Decimal(".6") and not exception:
        allowed = gross * Decimal(".6") + (eligible - gross * Decimal(".6")) / 2
    allowed = rounded(allowed)
    # Allocate the global limit proportionally, reconciling rounding to its total.
    works_allowed = rounded(debt_totals["9GF"] * allowed / eligible) if eligible else Decimal(0)
    allowed_debt_boxes = {"9GF": works_allowed, "9GH": allowed - works_allowed}
    wealth = max(gross - allowed, Decimal(0))
    liable = wealth > 1300000
    lower, scale = Decimal(0), Decimal(0)
    brackets = []
    for upper, raw_rate in BRACKETS:
        rate = Decimal(raw_rate)
        base = (
            max((min(wealth, Decimal(upper)) if upper is not None else wealth) - lower, 0)
            if liable
            else Decimal(0)
        )
        tax = base * rate
        scale += tax
        brackets.append(
            {
                "lower_bound": amount(lower),
                "upper_bound": amount(Decimal(upper)) if upper is not None else None,
                "rate": float(rate),
                "base": amount(base),
                "tax": amount(tax),
            }
        )
        if upper is not None:
            lower = Decimal(upper)
    discount = (
        max(Decimal(17500) - wealth * Decimal(".0125"), 0)
        if liable and wealth < 1400000
        else Decimal(0)
    )
    # The official simulator rounds scale tax and décote independently, then
    # subtracts them (e.g. wealth 1,374,026 gives 3,018 - 325 = 2,693).
    scale, discount = rounded(scale), rounded(discount)
    before_donations = max(scale - discount, 0)
    donation_totals = {key: Decimal(0) for key in ("france", "europe", "unknown")}
    previous, current = declaration.get("previous_deadline"), declaration.get("current_deadline")
    if bool(previous) != bool(current):
        raise ValueError("Provide both IFI filing deadlines or leave both unset")
    window_known = bool(previous and current)
    if window_known:
        previous, current = date.fromisoformat(previous), date.fromisoformat(current)
        if previous.year != year - 1 or current.year != year:
            raise ValueError(
                "IFI deadlines must belong to the previous and current declaration years"
            )
    for donation in declaration.get("donations", []):
        payment = date.fromisoformat(donation["payment_date"])
        if payment.year not in (year - 1, year) or (
            window_known and not previous < payment <= current
        ):
            raise ValueError(
                "IFI donation payment date is outside this declaration's donation window"
            )
        location = donation.get("recipient_location")
        if location not in (None, "france", "europe"):
            raise ValueError("Select a valid IFI donation recipient location")
        donation_totals[location or "unknown"] += money(donation["amount"])
    donation_totals = {key: rounded(total) for key, total in donation_totals.items()}
    donations = sum(donation_totals.values())
    reduction = min(rounded(donations * Decimal(".75")), Decimal(50000), before_donations)
    warnings = list(LIMITATIONS)
    if IFI_YEARS[year]["provisional"]:
        warnings.append("2027 IFI rules are provisional projections of the 2026 rules.")
    if declaration.get("donations") and not (
        window_known and declaration.get("donation_window_confirmed")
    ):
        warnings.append(
            "Donation filing deadlines are unverified; the donation reduction is provisional."
        )
    if exception:
        warnings.append(
            "Global debt limit waived on your confirmation that all eligible debts qualify for the non-tax-purpose exception: "
            + exception
        )
    return {
        "status": "ready",
        "year": year,
        "as_of": f"{year}-01-01",
        "provisional": IFI_YEARS[year]["provisional"]
        or bool(
            declaration.get("donations")
            and not (window_known and declaration.get("donation_window_confirmed"))
        ),
        "taxable_assets": amount(gross),
        "outstanding_debt": amount(outstanding),
        "eligible_debt": amount(eligible),
        "allowed_debt": amount(allowed),
        "net_taxable_wealth": amount(wealth),
        "liable": liable,
        "brackets": brackets,
        "gross_ifi": amount(rounded(scale)),
        "decote": amount(rounded(discount)),
        "ifi_before_donations": amount(before_donations),
        "eligible_donations": amount(donations),
        "donation_reduction": amount(reduction),
        "estimated_ifi": amount(before_donations - reduction),
        "warnings": warnings,
        "declaration_fields": declaration_fields(
            year,
            declaration,
            liable,
            asset_totals,
            allowed_debt_boxes,
            donation_totals,
            window_known and declaration.get("donation_window_confirmed"),
        ),
    }
