# Securities losses: 3VH and manual carryforwards

STATUS: DONE

Implemented on 2026-12-06. See [current securities-loss support](../../capital-losses.md)
for the rules, API and worked examples. The implementation and validation include
the engine, migration, API and Vue editor described below.

## Outcome and independence

Deliver manual opening-loss balances by origin income year, their use against
eligible securities gains, and a used/remaining/expiring summary. Include the
engine, storage, API, Vue and tests in this separately reviewable change.
It requires none of the other [tax-code chunks](../tax-return-codes-plan.md).

Support filing years **2021–2027**, reporting income years 2020–2026. Returns
remain independent: users enter opening balances manually, with no automatic
links to earlier returns.

## Current code and engine changes

`app/service/stock_tax.py` already nets signed current-year results across
statements and supplies 3VG or 3VH through `app/service/tax_service.py`.
The simulator currently ignores 3VH and has no previous-loss ledger.

Add focused capital-loss helpers in easyfrenchtax and backward-compatible
simulator inputs for opening balances. Keep raw current-year results, saved
openings and calculated outputs distinct. Calculate the taxable securities
gain before RFR and social contributions; preserve existing imports.

For income year `N`:

- Net current-year losses against eligible current-year gains first.
- Consume remaining gains with opening losses from `N−10` through `N−1`,
  oldest first, never below zero.
- An unused opening loss from `N−10` expires after year `N`; it cannot appear
  as usable in `N+1`. Show the final use year and expiring amount.
- A new net loss from `N` is available in `N+1` through `N+10`. Report it as a
  new closing balance rather than adding opening losses to current-year 3VH.
- Return opening, used, remaining, expired/expiring and new closing amounts by
  origin year. Estimation must never mutate saved opening balances.

Use the resulting securities gain for **12.8% income tax**, RFR and securities
social contributions. Ordinary securities assessed through the return use
**17.2% for filing 2021–2025** and **18.6% for filing 2026–2027**. Update only
that category; this chunk must not change investment, rental or employee-share
rates. If a reusable category helper already exists, extend it without making
this chunk depend on implementing the investment plan first.

Losses do not offset salary, dividends, rents, RSU acquisition gains or property
gains in 3VZ. Keep current acquisition-gain reporting and generated stock helpers
intact. Distinguish current-year results before opening-loss deductions from
the final derived 3VG, so an already-net figure is not reduced twice.

## Persistence, API and Vue

- Add one balance per tax return and origin income year, with uniqueness,
  nonnegative monetary amounts and cascading deletion. Defaults are empty;
  do not infer balances from existing returns.
- Add GET/PUT operations following the donation carryforward pattern. PUT
  atomically replaces the collection, rejects duplicate/out-of-range origins
  and malformed amounts, and preserves archive protections.
- Exclude balances and stock calculations when the stock group is disabled,
  while retaining its saved data. Balances must still work when there are no
  current statements or gains.
- Add **Add carryforward** / **Edit carryforward** beside the stock statement
  actions. Keep the editor hidden until opened. **Done** saves and closes;
  validation/network failure keeps it open without losing edits.
- Show used, remaining and expiring amounts in the main Stocks panel. Expose
  the final derived declaration gain/loss separately from the opening ledger.
- Refresh estimates after successful edits and clear stale results on errors.
  Add calculation details without removing existing estimate response keys.

## Complete implementation and acceptance

1. Add and test the pure ledger calculation, tax-base integration and historical
   securities rates. Preserve raw inputs for audit/display.
2. Add the migration, serialization, atomic API and estimation wiring.
3. Add the carryforward editor, main summary and before-prior-loss input labels.
4. Verify persistence, calculations and UI; document the rules and update the
   3VH entry in the support-gap reference.

Required cases include:

- Gains €10,000, current losses €2,000 and openings €3,000: taxable gain €5,000;
  tax, securities social contributions and RFR use that same result.
- Multiple origins: oldest losses are consumed first; excess losses do not
  reduce other income or produce a negative securities base.
- Both sides of the ten-year boundary, the final usable year, new current-year
  losses, no gains, no statements and repeated non-mutating estimates.
- Current-year 3VH excludes opening balances; the displayed final 3VG reflects
  used prior losses without applying them twice.
- Every supported filing year, particularly the 2025→2026 social-rate change.
- Atomic invalid replacement, duplicate origins, preserved existing stock
  records, disabled groups, archive errors and migration round trips.
- Add/Edit/Done flows, reopening saved values, save failure and summary refresh.

Run the backend suite, frontend tests/build and applicable lint checks. No
investment, annual-amounts or generic carryforward refactor is a prerequisite.

## Primary references

- [Loss ordering and ten-year carryforwards](https://www.impots.gouv.fr/particulier/questions/j-ai-realise-une-moins-value-mobiliere-comment-est-elle-prise-en-compte).
- [Official notice: 3VG after current and previous losses](https://www.impots.gouv.fr/sites/default/files/formulaires/2042/2025/2042_5104.pdf#page=13).
- [2026 gain guidance](https://simulateur-ir-ifi.impots.gouv.fr/calcul_impot/2026/aides/plus_values_gains.htm).
- [2026 social-rate change summary](https://www.impots.gouv.fr/www2/fichiers/documentation/brochure/ir_2026/pdf_integral/Brochure-IR-2026.pdf#page=46).
