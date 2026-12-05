from easyfrenchtax.donations import donation_rules

DONATION_TYPES = (
    {
        "code": "people_in_need",
        "label": "Donations to organizations helping people in need",
    },
    {
        "code": "public_interest",
        "label": "Donations to other public-interest organizations",
    },
    {
        "code": "religious_heritage",
        "label": "Donations for the preservation of religious heritage",
    },
    {
        "code": "european_people_in_need",
        "label": "Donations to organizations helping people in need established in another European country",
    },
    {
        "code": "european_public_interest",
        "label": "Donations to public-interest organizations established in another European country",
    },
    {
        "code": "political_party",
        "label": "Political party donations and membership contributions",
    },
    {
        "code": "election_campaign",
        "label": "Donations to finance an election candidate's campaign",
    },
)

DONATION_TYPE_CODES = tuple(donation_type["code"] for donation_type in DONATION_TYPES)
DONATION_TYPES_BY_CODE = {donation_type["code"]: donation_type for donation_type in DONATION_TYPES}


def donation_metadata(filing_year):
    rules = donation_rules(filing_year)
    result = []
    for category in DONATION_TYPES:
        code = category["code"]
        periods = []
        for value, label in rules.periods(code):
            box = rules.box(code, value)
            rate = 75 if box in ("7UD", "7VA", "7UQ", "7VM", "7UJ") else 66
            limit = (
                (1000 if value == "before_change" else rules.aid_limit)
                if box in ("7UD", "7VA", "7UQ", "7VM")
                else (rules.heritage_limit if box == "7UJ" else None)
            )
            periods.append(
                {
                    "value": value,
                    "label": label,
                    "tax_reduction": f"{rate}%",
                    "tax_return_box": box if filing_year < 2027 else None,
                    "ceiling": limit,
                }
            )
        guidance = "General 66% bucket, shared limit of 20% of taxable income."
        if code in ("people_in_need", "european_people_in_need"):
            guidance = (
                f"France and European aid share a {rules.aid_limit:,} EUR annual 75% ceiling. "
                "Excess transfers to the 66% bucket."
            )
            if filing_year == 2026:
                guidance += " Payments through 13 October have a 1,000 EUR sublimit; enter separate statements for each period."
        elif code == "religious_heritage":
            guidance = (
                "The separate 1,000 EUR 75% ceiling applies only to qualifying religious heritage "
                "payments from 15 September 2023 through 31 December 2025. Excess, and eligible "
                "general-interest payments outside this window, enter the 66% bucket. "
                "In 2023/2024 the recipient must be the Fondation du patrimoine; from 15 February "
                "2025 additional qualifying public-interest foundations are eligible. Check the receipt "
                "and beneficiary conditions; this category does not cover donations for religious worship."
            )
        elif code == "political_party":
            guidance += (
                " Party donations have a 15,000 EUR household tax-base cap; excess is excluded "
                "without carryforward. The separate 7,500 EUR per-person annual payment limit "
                "is not validated by this app."
            )
        elif code == "election_campaign":
            guidance += (
                " The party-donation cap does not apply. The separate 4,600 EUR per-person "
                "limit for the same election is not validated by this app."
            )
        if filing_year == 2027:
            guidance += " Calculation uses enacted rules; 2027 form box labels await publication."
        result.append(
            {
                **category,
                "filing_year": filing_year,
                "income_year": rules.payment_year,
                "periods": periods,
                "guidance": guidance,
            }
        )
    return result
