# Real estate fortune (IFI)

Enable **Real estate fortune (IFI)** in a tax return's information groups to
prepare its IFI declaration. The IFI tab shares the return's estimation endpoint
and summary with income tax. Each calculation has its own status and errors:
incomplete income inputs do not prevent an IFI result, and an IFI error does not
hide a valid income-tax result.

## January 1 property declaration

IFI on the 2026 return uses property values and liabilities on **January 1, 2026**,
while income tax on that return relates to 2025 income. **Transfer property
estimates** opens a preview from the family's Real Estate inventory. Review the
amounts, ownership on January 1 and principal-home eligibility. Current inventory
estimates have no valuation date. Known purchases after January 1 and sales before
January 1 are excluded; unknown acquisition dates and transactions on January 1
require explicit selection after checking ownership that day.

Enter one amount for the **household's combined ownership share**, before the
principal-home allowance. For a couple in the same IFI household owning a house
60/40, enter the value of their combined 100%. For a half share inherited with a
sibling outside that household, enter the value of the household's 50% interest.
There is no per-person ownership tracking. IFI household membership can differ
from income-tax membership; adult children attached for income tax have their own
IFI household. [Official household guidance](https://www.impots.gouv.fr/particulier/personnes-imposables-lifi).

The first version covers directly held taxable property. Select the principal-home
allowance only for an eligible directly owned home; only one property per
declaration can receive the 30% allowance. SCI/SCPI holdings, usufruct and special
exemptions are outside this version. [Official valuation guidance](https://www.impots.gouv.fr/particulier/patrimoine-taxable-lifi).

Applying a transfer changes the draft only. Existing transferred properties are
replaced only when explicitly selected, keeping their debt links; manual rows
remain. **Save IFI declaration** persists an annual snapshot. Subsequent inventory
changes or deletion leave the saved values intact. **Cancel transfer** discards the
preview; **Cancel edits** restores the last saved declaration. Properties can also
be added manually. Disabling IFI preserves saved data for later re-enabling.

Property names appear as labels with a pen button for inline editing. New
properties focus their name automatically; Enter finishes editing and Escape
cancels. Use the trash icon at the top right to remove a property. Selecting a
principal home clears the other selection, including when a transfer is applied.
Section information icons show explanatory details on hover, focus or click.
Labels and their inputs share aligned rows throughout the IFI form.

## Related debt

Link each liability to a declared property and enter its remaining amount on
January 1 and its eligible deductible amount before the global debt limit.
Use only liabilities borne by the household for taxable property. Remove or
reassign its debt rows before removing a property.

Special loans (including in-fine and no-term loans) and related-party restrictions
require manual eligibility adjustments. The app does not calculate amortization
schedules or theoretical IFI debt. Principal-home debt is deductible without a
30% reduction, but is capped at that home's taxable value. For taxable assets
above €5 million, the ordinary global limit allows 60% of their value plus half
the debt above that threshold. The form has no exception override.
[Official debt guidance](https://www.impots.gouv.fr/particulier/questions/que-puis-je-deduire-au-niveau-du-passif-de-limpot-sur-la-fortune-immobiliere).

## IFI donations

Record the recipient, receipt payment date, optional receipt reference and amount
allocated exclusively to IFI. Confirm eligibility under article 978; existing
income-tax donation categories do not establish it. Independently entered records
must not claim the same portion twice. IFI entries do not feed income-tax donation
calculations or change existing donation statements.

The eligible window starts the day after the previous IFI filing deadline and
ends on the applicable current deadline. Enter both deadlines and their filing
method/zone/source context, then confirm verification. Dates outside a supplied
window are rejected. If deadlines are unknown or unverified, the estimate can
still be saved and calculated but its donation reduction is explicitly provisional.
Only payment years N−1 and N can belong to return N. [Official donation guidance](https://bofip.impots.gouv.fr/bofip/11334-PGP.html/identifiant=BOI-PAT-IFI-40-20-20-20230503).

The reduction is 75% of eligible donations, capped at €50,000 and the IFI after
décote. Unused reduction creates neither an IFI refund nor a carryforward.

## Result and year coverage

The breakdown shows taxable assets after allowances, entered/eligible/allowed
debt, net taxable wealth, progressive brackets, décote, donation reduction and
estimated payable IFI. A reviewed declaration with zero wealth is distinct from
an unprepared declaration. Unsaved edits do not affect the displayed estimate.

Rules cover declaration years **2021–2026**. **2027** projects 2026 rules and is
always marked provisional. Unsupported years produce a separate IFI error.
Net wealth at or below €1.3 million owes no IFI. Above that threshold, the scale
starts at €800,000, with the décote applying below €1.4 million. For example,
€1.35 million net wealth gives €2,850 before the €625 décote, then €2,225 before
donations; a €1,000 eligible donation gives €1,475. [Official scale and example](https://www.service-public.gouv.fr/particuliers/vosdroits/F138).

Amounts are aggregated before rounding declaration totals to euros; gross IFI,
décote and the donation reduction are each rounded to euros before subtraction.
Checked against the [official 2024 simulator](https://simulateur-ir-ifi.impots.gouv.fr/ifi/2024/calcul_ifi/index.htm)
on December 10, 2026: €1,350,000 net wealth with a €1,000 donation gives €1,475;
€1,374,026 with a €1,001 donation gives €3,018 gross IFI minus €325 décote minus
€751 donation reduction, yielding €1,942.

The estimate is **before income-based IFI plafonnement and foreign IFI credits**.
These and unsupported ownership/exemption regimes require later work. IFI does
not change the existing income-tax `net_taxes`, social contributions or RFR.

## Tax return fields drawer

Open **Tax return fields** for the selected return to see the saved IFI declaration
alongside the income-tax boxes. Select **Property type for filing** for each
non-principal property, and **Recipient established in** for each IFI donation.
Existing declarations keep these categories unset until reviewed; their estimates
remain available. An eligible principal home is necessarily built property.

| Box | Amount or action shown |
| --- | --- |
| 0IF | Tick to attach the IFI declaration when net taxable wealth exceeds €1.3 million, including when donations reduce the payable tax to zero. |
| 9AA | Principal home after the 30% allowance. |
| 9AB | Other directly owned buildings. |
| 9BB | Other directly owned unbuilt property, excluding unsupported exemption regimes. |
| 9GF | Eligible works debt after property and global debt limits. |
| 9GH | Eligible other debt after limits; review theoretical IFI debt separately. |
| 9NC | Payments allocated to IFI for eligible organisations established in France. |
| 9NG | Payments allocated to IFI for eligible organisations in another eligible European state. |

These are whole-euro **filing inputs**, rather than the simulated payable tax or
the donation tax reduction. Rounding is performed per declaration box; capped debt
is apportioned across works and other debt, with rounding reconciled to total
allowed debt. The drawer refreshes on reopening and offers a refresh action.

Unknown property/recipient categories are flagged instead of assigned to a box.
Donation boxes are withheld until the applicable deadlines are verified. The
published forms for 2021–2026 are supported; 2027 box labels await publication.
Below the filing threshold, the drawer explains that no IFI fields are required
for the supported saved inputs. An IFI error leaves the other fields available.

Complete property details in annexe 2 and debt details in annexe 4; online filing
automatically reports those annex totals to the corresponding boxes. The drawer
links to the applicable official form. It does not prepare special situations,
plafonnement or foreign-tax-credit annexes. [Official 2026 form](https://www.impots.gouv.fr/sites/default/files/formulaires/2042-ifi/2026/2042-ifi_5478.pdf),
[official online-filing guidance](https://static.impots.gouv.fr/tdir/static/2026-04-22T13%3A52%3A58Z/aide/html/aide-teleir.htm).

## API

- `GET /api/tax-returns/<id>/real-estate-fortune` reads a snapshot or an empty,
  unreviewed declaration. Reading does not create records.
- `PUT` on the same path atomically replaces the reviewed declaration, including
  complete `assets`, `debts` and `donations` arrays. Stable string row IDs preserve
  links; `source_property_id` is optional inventory provenance. Money is serialized
  as decimal strings. The API rejects invalid precision/range, foreign row/source
  IDs, missing debt links, duplicate sources/receipts and multiple principal homes.
- `GET /api/tax-returns/<id>/estimation` includes `income_tax` status/error and a
  `real_estate_fortune` result with `disabled`, `unprepared`, `ready` or `error`
  status. Calculation errors return HTTP 200 with independent statuses; successful
  income-tax fields retain their existing top-level meanings. Failed calculations
  omit their numerical results. Missing/archived returns still return 404/410.
  A ready IFI result includes `declaration_fields` with a filing status, box
  amounts/checkbox instructions, guidance notes and the official source URL.

Asset rows accept nullable `property_kind` (`built`/`unbuilt`); donation rows accept
nullable `recipient_location` (`france`/`europe`). Omitting these optional keys on
an existing row preserves its classification. The filing-category migration adds
the columns without changing existing valuations, debts or donations.

Writes require IFI to be enabled and an active family/return. Optional API links
to an existing income-tax donation (`income_donation_id`) reject overlapping
positive allocations and prevent later positive income-tax claims on that linked
receipt. The UI accepts independent receipt entries and explains
the user's responsibility to avoid duplicate claims.

The API retains existing `debt_limit_exception_reason` values for compatibility;
the Vue form no longer offers an editor for this field.
