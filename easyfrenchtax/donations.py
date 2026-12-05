"""Income-tax donations, indexed by filing year (payment year + 1).

Sources, checked 2026-11-28:
https://bofip.impots.gouv.fr/bofip/5873-PGP.html/identifiant=BOI-IR-RICI-250-30-20260706
https://www.legifrance.gouv.fr/loda/article_lc/LEGIARTI000051200461/2025-12-06
https://simulateur-ir-ifi.impots.gouv.fr/calcul_impot/2026/aides/reductions_s.htm

Only the application's existing donation categories are covered. In particular,
religious heritage is not the temporary 2021/2022 relief for religious worship.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal


def money(value):
    if isinstance(value, bool):
        raise ValueError("Donation amounts must be finite nonnegative numbers")
    try:
        result = Decimal(str(value))
    except (ValueError, ArithmeticError) as error:
        raise ValueError("Donation amounts must be finite nonnegative numbers") from error
    if not result.is_finite() or result < 0:
        raise ValueError("Donation amounts must be finite nonnegative numbers")
    return result


def whole(value):
    return value.quantize(Decimal(1), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class DonationRules:
    filing_year: int
    aid_limit: int
    heritage_limit: int = 0

    @property
    def payment_year(self):
        return self.filing_year - 1

    def periods(self, category):
        if category in ("people_in_need", "european_people_in_need") and self.payment_year == 2025:
            return (
                ("before_change", "1 January–13 October 2025"),
                ("from_change", "14 October–31 December 2025"),
            )
        if category == "religious_heritage" and self.payment_year == 2023:
            return (
                ("before_change", "1 January–14 September 2023"),
                ("from_change", "15 September–31 December 2023"),
            )
        return (("annual", f"Payments in {self.payment_year}"),)

    def resolve_period(self, category, period=None):
        choices = dict(self.periods(category))
        if period is None:
            return next(iter(choices))
        if not isinstance(period, str) or period not in choices:
            raise ValueError("Select a valid payment period for this donation type and filing year")
        return period

    def box(self, category, period=None):
        period = self.resolve_period(category, period)
        if category in ("people_in_need", "european_people_in_need"):
            european = category == "european_people_in_need"
            if period == "from_change":
                return "7VM" if european else "7UQ"
            return "7VA" if european else "7UD"
        if category == "religious_heritage":
            return "7UJ" if self.heritage_limit and period != "before_change" else "7UF"
        return {
            "public_interest": "7UF",
            "european_public_interest": "7VC",
            "political_party": "7UH",
            "election_campaign": "7UF",
        }[category]


# Explicit coverage: new filing years require a review, not a last-year fallback.
DONATION_RULES = {
    2021: DonationRules(2021, 1000),
    2022: DonationRules(2022, 1000),
    2023: DonationRules(2023, 1000),
    2024: DonationRules(2024, 1000, 1000),
    2025: DonationRules(2025, 1000, 1000),
    2026: DonationRules(2026, 2000, 1000),
    2027: DonationRules(2027, 2000),
}
DONATION_BOXES = ("7UD", "7UQ", "7VA", "7VM", "7UF", "7VC", "7UH", "7UJ")


def donation_rules(filing_year):
    try:
        return DONATION_RULES[filing_year]
    except KeyError as error:
        raise ValueError(
            f"Donation estimation is unavailable for filing year {filing_year}"
        ) from error


def calculate_donations(filing_year, amounts, taxable_income, progressive_tax, carryforwards=None):
    """Calculate bases once; estimation never mutates the entered carryforwards.

    Amounts are aggregated per declaration box before half-up rounding. The
    2027 box keys are internal calculation identifiers, not published form labels.
    """
    raw = {box: money(amounts.get(box, 0)) for box in DONATION_BOXES}
    boxes = {box: whole(value) for box, value in raw.items()}
    carryforwards = carryforwards or {}
    has_donations = any(raw.values()) or bool(carryforwards)
    rules = donation_rules(filing_year) if has_donations or filing_year in DONATION_RULES else None
    year = filing_year - 1
    opening = {}
    for origin, amount in carryforwards.items():
        if type(origin) is not int or not year - 5 <= origin < year:
            raise ValueError("Carryforward origins must be one of the preceding five payment years")
        opening[origin] = whole(money(amount))
    if filing_year != 2026 and (boxes["7UQ"] or boxes["7VM"]):
        raise ValueError("7UQ/7VM payment periods apply only to filing year 2026")

    aid_limit = Decimal(rules.aid_limit if rules else 0)
    early = boxes["7UD"] + boxes["7VA"]
    late = boxes["7UQ"] + boxes["7VM"]
    early_eligible = min(early, Decimal(1000) if filing_year == 2026 else aid_limit)
    aid_eligible = early_eligible + min(late, aid_limit - early_eligible)
    aid_overflow = early + late - aid_eligible
    heritage_limit = Decimal(rules.heritage_limit if rules else 0)
    heritage_eligible = min(boxes["7UJ"], heritage_limit)
    heritage_overflow = boxes["7UJ"] - heritage_eligible
    political_eligible = min(boxes["7UH"], Decimal(15000))
    political_excluded = boxes["7UH"] - political_eligible
    current_general = (
        boxes["7UF"] + boxes["7VC"] + political_eligible + aid_overflow + heritage_overflow
    )
    capacity = whole(max(Decimal(str(taxable_income)), Decimal(0)) * Decimal("0.2"))
    available = capacity
    balances = []
    for origin, amount in sorted(opening.items()):
        consumed = min(amount, available)
        available -= consumed
        unused = amount - consumed
        expiring = unused if origin == year - 5 else Decimal(0)
        balances.append(
            {
                "origin_income_year": origin,
                "opening": float(amount),
                "consumed": float(consumed),
                "remaining": float(unused - expiring),
                "expiring": float(expiring),
                "expires_after_income_year": origin + 5,
            }
        )
    current_eligible = min(current_general, available)
    current_remaining = current_general - current_eligible
    balances.append(
        {
            "origin_income_year": year,
            "opening": float(current_general),
            "consumed": float(current_eligible),
            "remaining": float(current_remaining),
            "expiring": 0.0,
            "expires_after_income_year": year + 5,
        }
    )
    general_total = current_general + sum(opening.values(), Decimal(0))
    general_eligible = capacity - available + current_eligible

    def bucket(identity, label, rate, donated, eligible, limit, overflow, sources):
        return {
            "id": identity,
            "label": label,
            "rate": float(rate),
            "donated": float(donated),
            "eligible": float(eligible),
            "limit": float(limit),
            "reduction": float(eligible * rate),
            "overflow": float(overflow),
            "sources": sources,
        }

    buckets = [
        bucket(
            "aid_75",
            "Aid in France and Europe",
            Decimal("0.75"),
            early + late,
            aid_eligible,
            aid_limit,
            aid_overflow,
            {key: float(boxes[key]) for key in ("7UD", "7VA", "7UQ", "7VM")},
        )
    ]
    if heritage_limit or boxes["7UJ"]:
        buckets.append(
            bucket(
                "heritage_75",
                "Qualifying religious heritage",
                Decimal("0.75"),
                boxes["7UJ"],
                heritage_eligible,
                heritage_limit,
                heritage_overflow,
                {"7UJ": float(boxes["7UJ"])},
            )
        )
    buckets.append(
        bucket(
            "general_66",
            "General donations and carryforwards",
            Decimal("0.66"),
            general_total,
            general_eligible,
            capacity,
            general_total - general_eligible,
            {
                "7UF": float(boxes["7UF"]),
                "7VC": float(boxes["7VC"]),
                "7UH": float(political_eligible),
                "aid_overflow": float(aid_overflow),
                "heritage_overflow": float(heritage_overflow),
                "prior_carryforwards": float(sum(opening.values(), Decimal(0))),
            },
        )
    )
    potential = whole(
        (aid_eligible + heritage_eligible) * Decimal("0.75") + general_eligible * Decimal("0.66")
    )
    applied = min(potential, max(Decimal(str(progressive_tax)), Decimal(0)))
    return {
        "buckets": buckets,
        "carryforwards": balances,
        "summary": {
            "filing_year": filing_year,
            "income_year": year,
            "potential_reduction": float(potential),
            "applied_reduction": float(applied),
            "unused_reduction": float(potential - applied),
            "political_excluded": float(political_excluded),
        },
    }
