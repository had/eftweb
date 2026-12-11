# Real estate wealth: IFI declaration and computation

STATUS: DONE

Implemented on 2026-12-10. See [current IFI support](../real-estate-fortune.md)
for the Vue workflow, annual snapshots, calculation coverage and shared estimation
API. Includes the migration, calculation/API/UI regression coverage and live
workflow verification in an isolated database. Reference calculations were checked
against the official IFI simulator, including independent gross-tax/décote rounding.

## Outcome and placement

Add a **Real estate fortune (IFI)** tab to a tax return. Let the user transfer
property estimates from the family's Real Estate inventory into an annual
declaration, review their January 1 values, enter related deductible debt, and
record donations eligible for a 75% IFI reduction. Calculate and explain the
result using the integrated `easyfrenchtax/` package. This first version simulates
the payable IFI amount from properties, debt and donations within the existing
annual tax return workflow, subject to the limitations below.

The requested `frontend/src/views/TaxReturnsView.vue` currently lists returns;
the existing statement tabs live in `TaxReturnDetailView.vue`. Add the tab there
and an IFI configuration badge in `TaxReturnsView.vue`, following the current
navigation. Use Vue and Tailwind with the Flask API.

Interpret “decision year” as the selected return's **declaration/tax year N**:
IFI uses assets and debts on **January 1, N**, while the same return reports
income for N−1. For example, a 2026 return uses property values on January 1,
2026, alongside 2025 income. Show this distinction beside the transfer action
and inputs. [Official valuation guidance](https://www.impots.gouv.fr/particulier/patrimoine-taxable-lifi).

## Scope and calculation contract

- Start with directly held residential/other taxable property and manually
  entered eligible debt. Include the 30% principal-home allowance where eligible;
  permit only one qualifying principal home per IFI declaration. Confirm direct
  ownership and eligibility during review; the inventory flag alone is insufficient
  to establish eligibility, especially for historical returns or SCI holdings.
  [Valuation and allowance rules](https://www.impots.gouv.fr/particulier/patrimoine-taxable-lifi).
- Store one value per property for the **IFI household's combined ownership
  share**, before the principal-home allowance, with no per-person ownership
  tracking. Label the input **Value of the household's share on January 1**.
  For a property owned 60/40 by two members of the same IFI household, include
  their combined 100%; for a half share inherited with a sibling outside the
  household, include only the household's 50%. Let the user adjust transferred
  estimates to this combined value. Briefly explain that IFI household membership
  can differ from income-tax membership; no separate household-management workflow
  or ownership allocation between household members is required in this version.
- Calculate gross taxable property value after applicable allowances, eligible
  debt, deductible debt after statutory limits, and net taxable wealth floored
  at zero. Debt reduces the wealth base; donations reduce the resulting tax.
- Use the progressive scale only when net taxable wealth exceeds €1.3 million.
  Once liable, apply 0% up to €800,000, 0.5% to €1.3 million, 0.7% to €2.57 million,
  1% to €5 million, 1.25% to €10 million, and 1.5% above that. For wealth between
  €1.3 million and €1.4 million apply the décote of
  `17,500 − 1.25% × net taxable wealth`, with nonnegative limits.
  [Official scale and décote](https://www.service-public.gouv.fr/particuliers/vosdroits/F138).
- Apply the IFI donation reduction after the décote:
  `min(75% × eligible IFI donations, €50,000, IFI after décote)`.
  There is no refund or IFI carryforward of the unused reduction.
  [Donation reduction rules](https://bofip.impots.gouv.fr/bofip/11334-PGP.html/identifiant=BOI-PAT-IFI-40-20-20-20230503).
- Index IFI rules by `tax_return.year`, with references and explicit supported
  years. Verify historical rules for each enabled year; identify future-year
  assumptions as provisional. Use IFI-specific brackets and thresholds for the
  selected declaration year. Calculate income tax and IFI through the existing
  tax return estimation endpoint, with independent calculation/error handling so
  either result remains available when the other calculation fails.

This first version produces an estimate before the income-based IFI plafonnement
and foreign IFI credits; label that limitation beside the result. Those adjustments,
indirect holdings/SCI/SCPI valuation, usufruct rules, professional-property
exemptions and special partial exemptions require later work. Allow manual entry
of directly held properties missing from inventory. Flag unsupported situations
instead of presenting them as fully calculated.

## User workflow

### Enable and transfer property values

1. Add `has_real_estate_fortune` to return configuration, defaulting to false for
   existing records. Extend `TaxReturnFormModal.vue`, API validation and return
   serialization. Enabling reveals the IFI tab even when all other groups are off;
   disabling preserves its saved declaration and excludes it from active results.
2. In a new `RealEstateFortuneSection.vue`, offer **Transfer property estimates**.
   Load the family's existing `/api/families/<id>/properties` data into an editable
   preview showing name, estimate, principal-home status, acquisition/sale dates,
   and inclusion in this declaration. Prefilter by ownership on January 1, N;
   require review of unknown dates and transactions on that day.
3. Explain that inventory estimates are current values without a valuation date.
   Let the user review/correct the value of the household's combined share on
   January 1 and principal-home status for N before saving the transfer. Do not
   ask for an ownership breakdown by person. Properties sold
   after January 1 can still belong in that year's declaration; properties bought
   later cannot be included merely because they are in today's inventory.
4. Save an annual snapshot. Support add/edit/remove and explicit zero amounts.
   Later inventory edits, sale or deletion must not modify the declaration.
   Reopening a return must load its saved snapshot without retransferring.
5. On another transfer, show additions and proposed changes. Use source-property
   identity to prevent duplicates; require explicit selection of replacements,
   preserve manual rows and debts, and never overwrite saved edits automatically.
   Cancellation makes no persistent changes. Keep earlier years independent.

### Enter related debt

Provide debt rows linked to declared properties, with a description, category,
January 1 outstanding amount, and **eligible deductible amount before the global
debt limit**. Explain that this is the remaining eligible liability, rather than
the original loan or annual repayments. Restrict links to this return's properties;
require debts to be removed or reassigned before their property can be removed.

Only qualifying liabilities existing on January 1 and borne by the IFI household
can offset taxable assets. Apply the statutory global limitation when taxable
assets exceed €5 million and eligible debt exceeds 60% of their value: ordinarily
only half of the excess debt is deductible. Show entered versus allowed debt.
[General debt conditions and limit](https://www.impots.gouv.fr/particulier/patrimoine-taxable-lifi).

Treat the eligible amount as an explicit user-reviewed input for special loans,
related-party restrictions and other adjustments; do not subtract every outstanding
balance automatically. During implementation, verify principal-home debt treatment
separately from ordinary partial exemptions, in-fine/no-term loan rules, and the
non-tax-purpose exception to the global limit. Explain unhandled adjustments and
support a documented, explicit exception where the calculation allows one.
[Detailed debt guidance](https://bofip.impots.gouv.fr/bofip/11364-PGP.html/identifiant=BOI-PAT-IFI-20-40-10-20240605).

### Record IFI donations

Provide dedicated donation rows with recipient, payment date, receipt reference
if available, and amount allocated to IFI. Require confirmation that the recipient
and donation qualify under article 978; existing 75% income-tax categories do not
establish IFI eligibility. Keep existing income-tax donation records unchanged.
[Eligible donations and allocation rule](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000037988624).

Show the IFI donation window: after the previous year's filing deadline through
the current year's applicable deadline, inclusive at the end. Store the applicable
deadline context for the return and validate dates once known; do not assume the
calendar income year or hard-code one deadline for every household. Mark an
unknown future deadline as provisional and request confirmation before treating
its window as verified. [Payment-period guidance](https://bofip.impots.gouv.fr/bofip/11334-PGP.html/identifiant=BOI-PAT-IFI-40-20-20-20230503).

Require an explicit IFI allocation and explain that the same portion cannot also
receive an income-tax benefit. Do not import income-tax donations automatically,
send IFI rows to `easyfrenchtax/donations.py`, or silently carry unused amounts into
income-tax reductions. Reject overlapping allocations where a receipt is linked
to an existing donation; clearly explain that independent manual entries require
the user to avoid duplicate claims.

## Data, API and engine implementation

1. **Persistence and migration.** Extend `app/family/models.py` with the opt-in flag
   and a one-to-one IFI declaration per tax return. Store review/valuation context,
   donation-window context, and child asset/debt/donation records. Asset snapshots
   retain name, declared value for the household's combined share and allowance
   eligibility, with no per-person ownership records; an optional inventory
   reference is provenance only and must survive source deletion through nullable
   linkage without cascading declaration loss. Use fixed-precision decimal money,
   database constraints, return-owned child cascades and additive Alembic migration.
   Existing returns remain disabled with no implicit property backfill.
2. **Validated API.** Add `app/api/real_estate_fortune.py`, register it in
   `app/api/__init__.py`, and expose GET/PUT
   `/api/tax-returns/<id>/real-estate-fortune` for the declaration. PUT atomically
   saves the explicit full declaration; omitted unrelated return settings and
   annual amounts remain unchanged. Validate payload shape, row identifiers,
   required review context, dates, finite nonnegative amounts, precision/range,
   debt eligibility bounds and principal-home uniqueness before committing.
   Enforce active family/return protections and reject cross-family source IDs,
   cross-return row/debt links and writes while the group is disabled. Previewing
   transfers and GET/estimation requests must never create or change records.
3. **Calculation.** Add a pure, independently callable
   `easyfrenchtax/real_estate_fortune.py` helper with explicit year rules and a
   structured breakdown. Keep all arithmetic in the package, using Decimal and
   verified tax rounding rules; aggregate before rounding at statutory stages.
   Retain existing `easyfrenchtax` imports and income-tax behavior.
4. **Estimation integration.** Extend the existing
   `GET /api/tax-returns/<id>/estimation` endpoint and
   `app/service/tax_service.py` to calculate income tax and IFI for the same return.
   No separate IFI estimation endpoint or filing workflow is needed. Isolate
   calculation failures: an unsupported income-tax year or salary error must not
   prevent a valid IFI result, and an IFI error must not discard a valid income-tax
   result. Return explicit status/errors for each calculation; unavailable results
   must not appear as zero or stale successful totals. Keep request-level
   not-found/archive errors unchanged. Add an IFI result containing declaration
   status, year/as-of date, taxable assets, entered/allowed debt, net wealth,
   liability threshold result, brackets, décote, donation totals/reduction,
   estimated IFI, and limitations. Distinguish disabled/unprepared from a prepared
   declaration owing zero. Preserve existing successful income-tax response fields
   and `net_taxes`, social taxes and RFR semantics; display IFI as a separate metric
   in the same return's `TaxReturnSummary.vue`.
5. **Vue integration.** Add the section to the existing tab system with property,
   debt and donation forms, save/cancel/removal actions, an accessible calculation
   breakdown, and loading/error/retry states. Refresh the existing return estimation
   endpoint after successful saves. Show each calculation's result or error
   independently, retaining the other successful result when one fails. Suppress
   stale responses when changing family/return and stale totals for the failed
   calculation. Reuse existing currency formatting and UI components.
6. **Documentation.** Add `doc/real-estate-fortune.md` describing valuation dates,
   transfer snapshots, eligible debt/donations, year coverage and limitations.
   Keep README focused on setup; add only configuration/migration information if
   needed. No legacy Flask template or FastAPI migration work is required here.

## Acceptance and verification

- Transfer, correct, save and reload a declaration. Subsequent inventory changes
  and deletion leave it intact; a repeated transfer neither duplicates assets nor
  silently replaces saved values. Test historical ownership, unknown dates,
  January 1 boundaries, combined household share review and principal-home
  eligibility. Verify that 60/40 ownership within the household includes 100%,
  while a half share with an external co-owner includes 50%, without per-person
  ownership inputs or records.
- Test exactly €1.3 million (zero IFI), just above it, every bracket boundary,
  and both ends of the décote interval. At €1.35 million net wealth, gross IFI is
  €2,850 and décote €625, giving €2,225 before donations. A €1,000 eligible donation
  then produces €1,475 before deferred adjustments.
- Verify debt can move wealth below the threshold and cannot create negative
  wealth or tax. Cover ordinary debt and the global cap: for €6 million taxable
  assets and €4 million eligible debt subject to the limit, allowed debt is
  €3.8 million and net taxable wealth is €2.2 million.
- Test eligible and ineligible donation dates, the €50,000 reduction cap, tax lower
  than the reduction, zero liability, explicit allocation/no double benefit, and
  absence of refund/carryforward. Existing income-tax donations remain unchanged.
- Test decimal aggregation/rounding, invalid and excessive values, atomic failure,
  foreign identifiers, archived families/returns, migration upgrade/downgrade and
  preservation of existing properties, statement settings and annual amounts.
- Cover IFI-only returns, disable/re-enable retention, incomplete versus zero,
  unsupported/provisional IFI years, accessible tab/form behavior, failed saves,
  retry and stale-request handling. Verify the existing estimation endpoint returns
  both results on success, IFI with an income-tax error, and income tax with an IFI
  error; both failures remain explicit. Preserve existing successful income-tax
  fields and request-level not-found/archive behavior, and ensure the UI presents
  each calculation's status independently within the same tax return.
- During implementation, run focused engine/API/Vue tests, then the backend and
  frontend suites, frontend production build and applicable lint checks. Compare
  representative results against the official IFI simulator for verified years.
