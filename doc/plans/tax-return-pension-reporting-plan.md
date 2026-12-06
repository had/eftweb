# Pension reporting: capture 6QS

## Outcome and independence

Capture the explicit **6QS amount for taxpayer 1** in eftweb and retain it in
easyfrenchtax. Explain its future pension-ceiling purpose without changing the
current return's tax. This is a standalone implementation and commit; none of
the other [tax-code chunks](tax-return-codes-plan.md) are prerequisites.

Support filing years **2021–2027**, reporting income years 2020–2026. The agreed
scope is capture only. Pension deduction-ceiling calculations, unused-ceiling
carryforwards, spouse pooling, new voluntary PER workflows, 6QT/6QU and 8xx are
excluded.

## Meaning and timing

6QS reports qualifying retirement contributions already deducted or exempt.
Do not deduct them again from salary or global taxable income. They are not
another input to the existing 6NS/6NT voluntary-payment deduction.

For example, the **2026 return for 2025 income** reports 6QS amounts affecting
the ceiling for **contributions made during 2026**, which are considered on the
following return. This chunk does not calculate that ceiling or link returns.

## Implementation

1. Add an explicit 6QS TaxField to easyfrenchtax and retain it as reporting input.
   Include a clear description of its future purpose. It must not change current
   taxable income, RFR, income tax, social contributions or donation calculations.
   Keep existing import paths and PER behavior intact.
2. Add a nullable decimal `box_6qs` annual amount to the tax return, serialization
   and validated GET/PUT annual-amounts API. Retain archive protections and
   existing nonnegative monetary precision rules; old records remain unset.
3. Introduce the small **Annual amounts** card below the tax summary if absent,
   or extend it with only this field. Label it 6QS and taxpayer 1 explicitly and
   explain why saving it does not lower the current estimate. 3VZ/4BA are not
   required before this card can work.
4. Pass the explicit amount to the library and expose it as captured/reporting
   data. Refresh the estimate after successful edits, with normal error handling.
5. Test and document capture-only support; update the pension clarification in
   the support-gap reference without claiming that ceilings are calculated.

Preserve the existing generic **Supplementary pension contributions** statement
field and its saved values. Its meaning is not established, so do not relabel,
automatically copy, aggregate or migrate those values into 6QS. The new input is
an explicit annual tax-box total. It remains independent of salary/IFU/stock
toggles. Extend any existing annual API/card additively and preserve omitted
sibling keys.

## Acceptance

- Saving and reloading 6QS retains its amount, including explicit zero and an
  unset value, without altering current tax, social contributions or RFR.
- Taxpayer-1 labeling and the filing-year/income-year explanation are clear in
  all supported years. No second taxpayer's contributions are silently assigned
  to 6QS.
- Existing generic pension statement values remain unchanged and do not populate
  6QS automatically. Existing 6NS/6NT behavior remains unchanged.
- The annual input works without salary statements and is not excluded by
  disabling another statement group.
- Verify nonnegative amount validation, archive errors, additive migration/data
  preservation, sibling-key preservation where applicable, save failures and
  reload flows. Run backend tests, frontend tests/build and applicable lint checks.

## Primary reference

[Official 6QS guidance and the following contribution year's ceiling](https://simulateur-ir-ifi.impots.gouv.fr/calcul_impot/2026/aides/charges.htm).
