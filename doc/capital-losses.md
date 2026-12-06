# Securities losses and manual carryforwards

Support covers filing years **2021–2027**, reporting income years 2020–2026.
Rules live in `easyfrenchtax/capital_gains.py`. TaxSimulator calculates the
securities base before RFR and taxes; eftweb saves manual opening balances and
shows their calculated use without changing source statements or stock helpers.

## Calculation order and expiry

For income year N, current-year gains and losses are netted first. Any remaining
gain uses opening losses from N−10 through N−1, oldest first. Losses cannot make
the securities base negative or reduce salary, dividends, rents or acquisition
gains. No property-gain input is added by this implementation.

A loss originating in year Y is usable through income year Y+10. An unused
balance in its final usable year is shown as expiring and excluded from next
year's remaining amount. A new net loss from N becomes a closing balance usable
from N+1 through N+10. Estimating a return never rewrites its saved openings or
reads or updates another return.

| Example for filing 2026 / income 2025 | Result |
| --- | --- |
| Gains €10,000, current losses €2,000, openings €3,000 | Taxable securities gain €5,000; income tax €640; securities social contributions €930; RFR contribution €5,000. |
| Opening loss from 2015 €1,000, current net gain €700 | €700 used; €300 expires after income year 2025 and is unavailable for 2026 income. |
| Current net loss €400 and opening €3,000 from 2024 | 3VH €400; no opening loss consumed; €3,400 available next year. |

The resulting gain feeds income tax at 12.8%, the securities social base and
RFR. The ordinary securities social rate is **17.2% for filing 2021–2025** and
**18.6% from filing 2026 within the supported scope**. This changes neither
life-insurance, rental nor employee-share contribution rates. Monetary balances
retain decimal precision; declaration boxes use the application's existing
whole-euro display and reporting conventions.

## Entering and reviewing balances

Enable Stock gains/losses on the tax return. **Add carryforward** opens the
hidden panel; it becomes **Edit carryforward** when opening amounts exist.
Enter each unused loss under its original income year, not the filing year or
the year the loss was first brought forward. **Done** saves and closes after
success; errors leave the editor and draft available for retry. A failed initial
load cannot overwrite saved balances with blanks.

The main panel shows prior losses used, remaining balances for next year and
unused amounts expiring this year. The editor lists each origin, use, new loss,
closing amount and final usable income year. Enter the calculated closing
balances manually in the next return: there is no automatic cross-return link.

Source capital results must be **before prior-year loss deductions**. The saved
current-year aggregate and source contributions remain unchanged. The final
3VG shown in the Stocks panel and tax-return-fields drawer includes prior losses
used; 3VH contains only the current-year net loss, not the opening ledger.

Disabling the stock group preserves statements and balances while excluding
both from estimates. Re-enabling it restores their use. Archived families and
returns cannot be changed.

## Persistence and API

Apply the normal database migrations before using the updated backend. The new
table has one nonnegative balance per tax return and origin year, with cascading
deletion. Existing returns start with no opening balances; no history is inferred.

`GET/PUT /api/tax-returns/<id>/capital-loss-carryforwards` reads or atomically
replaces up to ten rows of `{origin_income_year, amount}`. Duplicate origins,
out-of-window years and invalid monetary amounts are rejected without changing
saved rows. Zero amounts are valid. PUT `[]` clears the openings.

Stock listing retains `statements` and final `aggregate`, adding
`current_year_aggregate` and `capital_gains`. The estimate also returns
`capital_gains`, including the taxable gain, declaration boxes, usage, expiry,
per-year ledger and next-year closing balances. Existing estimate keys remain.

## Sources

- [Official loss ordering and ten-year carryforwards](https://www.impots.gouv.fr/particulier/questions/j-ai-realise-une-moins-value-mobiliere-comment-est-elle-prise-en-compte).
- [Declaration notice: 3VG after current and previous losses](https://www.impots.gouv.fr/sites/default/files/formulaires/2042/2025/2042_5104.pdf#page=13).
- [2026 gain guidance](https://simulateur-ir-ifi.impots.gouv.fr/calcul_impot/2026/aides/plus_values_gains.htm).
- [2026 securities social-rate change](https://www.impots.gouv.fr/www2/fichiers/documentation/brochure/ir_2026/pdf_integral/Brochure-IR-2026.pdf#page=46).
