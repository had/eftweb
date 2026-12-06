# Already-taxed property gains: 3VZ

STATUS: DONE

Implemented on 2026-12-06. See [current 3VZ support](../../property-gains.md)
for the rules, opt-in Income statements form and annual-amounts API. Verified
with the backend and frontend suites, migration round trips, production build
and lint checks.

## Outcome and independence

Let a user enter the annual 3VZ amount and include it in reference fiscal income
(RFR), without charging income tax or social contributions again. This is a
complete standalone change; none of the other
[tax-code chunks](../tax-return-codes-plan.md) must land first.

Cover filing years **2021–2027**, reporting income years 2020–2026. Accept the
annual declared amount, not sale proceeds or an estimate calculated from the
property inventory. No disposal calculator, notary-tax calculator or new
high-income contribution calculation is included.

## Implementation

1. Add an explicit 3VZ input to easyfrenchtax. Add it once to RFR and leave income
   tax, social contributions, taxable income and donation bases unchanged.
   Securities losses must not offset this property-gain amount. Preserve imports
   and existing results when the field is unset.
2. Add a nullable decimal `box_3vz` annual amount on the tax return, serialization
   and validated GET/PUT annual-amounts access. Preserve archive protections and
   existing nonnegative monetary precision rules. Existing records stay unset.
3. In **Income statements**, add **Add property gains** to reveal 3VZ fields.
   Keep saved amounts visible for editing, with save, cancel and removal actions.
   Explain that the gain was already taxed and is reported for RFR. This UI and
   the annual-amounts API need not wait for 4BA or 6QS.
4. Wire the stored amount through `app/service/tax_service.py` and refresh the
   estimate after successful edits. Clear stale values on errors and show save
   failures without losing user input.
5. Add focused tests and documentation for 3VZ. Update its support-gap coverage
   without claiming that other planned fields have been implemented.

If annual-amounts infrastructure already exists, extend it additively. Omitted
payload keys must preserve sibling amounts. Keep this amount independent of
salary, IFU and stock group toggles. Do not migrate property values into 3VZ.

## Acceptance

- Given an existing return and 3VZ €10,000, RFR increases by exactly €10,000;
  income tax and social contributions do not change.
- A zero/unset value preserves the existing result. A 3VZ-only return works
  without salary, IFU or stock statements.
- Securities losses, including any subsequently implemented carryforwards, do
  not reduce 3VZ. Test this alongside the current gain/loss inputs without
  requiring the loss-carryforward feature to exist.
- Verify all seven filing years, monetary validation, archive errors, data
  round trips, migration preservation and sibling-key preservation where the
  shared annual API already exists.
- Exercise save/edit/reload, error handling and estimate refresh in Vue. Run
  backend tests, frontend tests/build and applicable lint checks.

## Primary reference

[Why an already-taxed gain must still be declared for RFR](https://www.impots.gouv.fr/particulier/questions/pourquoi-dois-je-mentionner-sur-la-declaration-des-revenus-ma-plus-value).
