# Already-taxed property gains: 3VZ

Support covers filing years **2021–2027**, reporting income years 2020–2026.
In **Income statements**, choose **Add property gains** to reveal the annual
3VZ field. The form stays hidden until requested and opens automatically for
saved property gains. If needed, enable Income statements in the return settings
to add the first property-gain amount. Existing gains remain accessible in the
Income statements tab even when employment statements are disabled.

This is the taxable property gain already declared and taxed at disposal, rather
than sale proceeds or a property's inventory value. The official instructions
require reporting it for reference fiscal income (RFR), without another income
tax or social contribution charge. The engine adds the amount once to RFR and
leaves taxable income, donation bases, income tax and social contributions
unchanged. Securities losses and their carryforwards do not reduce it.

The form identifies both the filing year and the preceding income year. **Save
property gains** persists edits and refreshes the estimate. **Cancel** dismisses
an unsaved addition; **Remove property gains** clears the saved amount and hides
the form. Saving a blank also clears it; zero remains an explicit zero. Save
failures preserve the draft. Load failures clear stale values and prevent saving
until loading succeeds. The
**Tax return fields** drawer also includes saved 3VZ, using the application's
whole-euro declaration rounding.

## Storage and API

Apply the normal database migrations before using this feature. Tax returns
store a nullable decimal `box_3vz`; existing records remain unset. No amount is
inferred from property records or other tax returns.

`GET /api/tax-returns/<id>/annual-amounts` returns:

```json
{"box_3vz": "10000.25", "box_4ba": null}
```

`PUT` accepts an object containing supported annual fields: `box_3vz` and
[`box_4ba` rental profit](rental-profit.md). Values must be finite, nonnegative monetary amounts
with at most two decimals, below €10 billion. `null` or an empty string clears
the field; omitted keys retain saved amounts. Unknown keys and malformed
values return 400 without changing saved values. Archived families or returns
return 410, and missing returns return 404. Amounts are serialized as decimal
strings or `null`, including in tax-return serialization.

The integrated engine input is `TaxField.PROPERTY_GAIN_3VZ`. eftweb supplies it
independently of statement-group switches. Unset returns preserve existing
calculation results.

This chunk adds no property-disposal calculator, notary-tax calculator or
high-income contribution calculation. 6QS remains planned separately. The
[archived support snapshot](plans/archived/tax-support-gaps.md)
describes earlier coverage; this document records current 3VZ support.

## Primary reference

[Official explanation of 3VZ and RFR](https://www.impots.gouv.fr/particulier/questions/pourquoi-dois-je-mentionner-sur-la-declaration-des-revenus-ma-plus-value).
