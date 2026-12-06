# Net unfurnished rental profit: 4BA

STATUS: DONE

Implemented on 2026-12-06. See [current 4BA support](../../rental-profit.md)
for the calculation, opt-in Income statements form and annual-amounts API.
Verified with the backend and frontend suites, migration round trips,
production build and lint checks. 6QS remains deferred.

## Outcome and independence

Let a user enter annual net taxable unfurnished rental profit in 4BA and include
it in the estimate using the existing easyfrenchtax rental calculation. Deliver
this as its own change without depending on the other
[tax-code chunks](../tax-return-codes-plan.md).

Cover filing years **2021–2027**, reporting income years 2020–2026. This is a
tax-box input, not a rent/expense ledger, a property-value input or a 2044
calculator. New rental-deficit fields and new rental regimes are excluded.

## Implementation

1. Reuse `TaxField.REAL_RENTAL_PROFIT_4BA` and the existing rental module instead
   of creating another profit calculation. Confirm its inclusion in progressive
   income, RFR and the ordinary rental social base. Keep **17.2%** ordinary
   unfurnished-rental social contributions across this filing-year scope;
   investment/securities rate changes must not affect this category.
2. Add a nullable decimal `box_4ba` annual amount to the tax return and serialize
   it through a validated GET/PUT annual-amounts API. Use existing archive and
   nonnegative monetary precision rules. Existing data remains unset and is not
   backfilled from property inventory.
3. In **Income statements**, add **Add rental profit** to reveal 4BA, following
   the existing opt-in property-gains flow. Explain that this is the net taxable
   profit from the rental declaration, not gross receipts. Include save, cancel
   and removal actions; no 6QS fields are introduced.
4. Map the annual amount through `app/service/tax_service.py` into the existing
   engine input. Keep it independent of salary, investment and stock toggles.
   Refresh estimates after edits and handle errors without stale totals.
5. Add focused persistence/calculation/UI coverage and document the new input.
   Update the relevant support-gap coverage only.

Extend the existing annual-amounts API and income forms additively: omitted sibling keys
must keep their saved values. Do not refactor unrelated rental regimes or expose
all existing library rental fields as part of this chunk.

## Acceptance

- A positive 4BA value reaches the existing rental helper and changes progressive
  income, RFR and the rental social base consistently. For a simple €10,000
  profit with no deficits, the rental social component is €1,720.
- Zero/unset preserves previous results. Rent-only returns work without salary,
  IFU or stock statements, and no salary deduction is applied to rent itself.
- Cover all seven filing years, including 2026/2027 remaining at 17.2%, and
  regression-test existing rental branches without adding new UI inputs.
- Verify save/edit/reload, amount validation, archived returns/families,
  additive migration preservation and sibling-key preservation where applicable.
- Verify that other statement toggles do not exclude the annual rental amount.
  Exercise estimate refresh and save failures in Vue; run backend tests,
  frontend tests/build and applicable lint checks.

## Primary references

- [Official rental social contributions](https://www.impots.gouv.fr/particulier/questions/je-donne-un-bien-en-location-dois-je-payer-des-prelevements-sociaux).
- [2026 declaration notice and rental calculation worksheet](https://www.impots.gouv.fr/sites/default/files/formulaires/2042/2026/2042_5477.pdf).
