# Donations and tax-return estimates

Rules checked on 2026-11-28. **Tax-return year means filing year**: the 2026
return covers donations paid in 2025. These are income-tax reductions, not
refundable credits or deductions from income.

## Statements and periods

Enter the full donated amount, including excess above a preferential ceiling.
The estimate applies ceilings and transfers; saving is not blocked by a tax cap.

Use separate statements for each period when the form offers a selector:

- Filing year 2024, religious heritage: before 15 September 2023, or from that date.
- Filing year 2026, France/European aid: through 13 October 2025, or from 14 October.

Existing affected entries default to the **earlier period**. Check receipts and
edit the period where needed. Other categories/years use an annual period.

| Category | Treatment | Published boxes for filing year 2026 |
| --- | --- | --- |
| Aid organizations in France | Shared 75% aid bucket, then overflow at 66% | 7UD (early), 7UQ (late) |
| European aid organizations | Same aid ceiling as France | 7VA (early), 7VM (late) |
| Domestic public-interest organizations | General 66% bucket | 7UF |
| European public-interest organizations | General 66% bucket | 7VC |
| Qualifying religious heritage | Independent 75% bucket during its eligibility window, then overflow at 66% | 7UJ |
| Political party gifts and membership contributions | General 66% bucket, after a €15,000 household tax-base cap | 7UH |
| Election-campaign gifts | General 66% bucket; no party-gift tax-base cap | 7UF |

Selecting a category represents the user's classification of an eligible gift.
Retain receipts and check beneficiary conditions. Heritage relief applies to
specified restoration projects and foundations, not donations for religious
worship. In payment years 2023/2024 the recipient is the Fondation du patrimoine;
additional qualifying foundations become eligible from 15 February 2025.

## Year-specific ceilings

| Filing year | Payment year | Shared France/Europe aid ceiling at 75% | Independent heritage ceiling at 75% |
| --- | --- | --- | --- |
| 2021–2023 | 2020–2022 | €1,000 | None; eligible general-interest gifts use 66% |
| 2024 | 2023 | €1,000 | €1,000 for qualifying payments from 15 September |
| 2025 | 2024 | €1,000 | €1,000 |
| 2026 | 2025 | €2,000 overall, including a €1,000 early-period sublimit | €1,000 |
| 2027 | 2026 | €2,000 | None under enacted rules; general 66% treatment |

For 2025 payments, combine France and European aid within each period:
`early eligible = min(early total, 1000)`, then
`late eligible = min(late total, 2000 - early eligible)`.
For example, €1,500 early plus €100 late gives €1,100 eligible at 75%, with €500
transferred to the 66% bucket. Unused late capacity cannot increase the early
sublimit. Qualifying 75% amounts do not consume the 20%-of-income capacity.

Party gifts above the €15,000 household tax-base cap are excluded permanently,
without overflow or carryforward. The app explains, but does not validate,
the separate €7,500 per-person annual party-payment limit or the €4,600
per-person limit for the same election.

Filing-year-2027 calculations use enacted rules; official form box labels await
publication. New years require an explicit rules review. Other exceptional
schemes, including Mayotte, Chambord and historical religious-worship relief,
are outside this implementation.

## Manual carryforwards and tax application

The general 66% bucket combines eligible general-interest and political gifts,
preferential-bucket overflow, and prior-year balances. It is limited to 20% of
nonnegative taxable income subject to the progressive scale. Eligible excess
can be used during the next five payment years.

Enter remaining **donation amounts**, not reductions, by original payment year.
Open the editor with **Add carryforward**, just before **Add donation statement**.
Once opening balances are saved, the button reads **Edit carryforward**. Use
**Done** to save changes and close the panel. If saving fails, the panel stays
open with your entries and the error message.
The main Donation statements panel summarizes amounts used and remaining for
next year, with expiring unused amounts shown separately.

For filing year 2026/payment year 2025, opening balances are from 2020–2024.
Balances are used oldest first, before current gifts. Results show opening,
consumed, remaining and expiring amounts. Unused balances expire after the fifth
subsequent payment year; current excess keeps the current payment year as origin.

Enter the resulting balances manually on future returns. Other returns are not
read or updated. Saving opening balances replaces the entered list; estimates
never change it. Disabling donation statements preserves records but excludes
both current gifts and opening balances from estimates.

The potential reduction is applied only against progressive income tax, before
credits. It cannot offset flat-rate investment taxes or social contributions.
Insufficient tax does **not** make unused reduction refundable or carryforward-
eligible. Only donations exceeding the income limit create carryforwards.
Donations do not consume the €10,000 annual fiscal-advantages ceiling.

Entries are stored to cents. Declaration totals are aggregated per box before
half-up whole-euro rounding; the combined reduction is also rounded to whole
euros. Donation calculations use decimal arithmetic.

## Implementation and official references

- [Engine rules](../easyfrenchtax/donations.py), [estimator](../app/service/tax_service.py), and [form metadata](../app/family/donation_types.py).
- [Calculation fixtures](../tests/test_donations.py), [API coverage](../tests/test_donation_api.py), and [migration coverage](../tests/test_donation_migration.py).
- [BOFiP: limits, tax application and five-year carryforwards](https://bofip.impots.gouv.fr/bofip/5873-PGP.html/identifiant=BOI-IR-RICI-250-30-20260706).
- [Historical Article 200: €1,000 aid ceiling for 2020–2023 payments](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000045764695/2022-05-07).
- [Heritage relief legislation](https://www.legifrance.gouv.fr/loda/article_lc/LEGIARTI000051200461/2025-12-06).
- [DGFiP 2026 simulator: period boxes and overflow](https://simulateur-ir-ifi.impots.gouv.fr/calcul_impot/2026/aides/reductions_s.htm).
- [DGFiP political gifts and payment limits](https://www.impots.gouv.fr/particulier/questions/jai-fait-des-dons-un-parti-politique-que-puis-je-deduire).
