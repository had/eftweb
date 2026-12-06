# Net unfurnished rental profit: 4BA

Support covers filing years **2021–2027**, reporting income years 2020–2026.
In **Income statements**, choose **Add rental profit** to reveal 4BA. Enter the
annual net taxable unfurnished rental profit from your rental declaration,
after deductible expenses. This is not gross rent, a property's value, a
furnished-rental amount or a rental deficit.

**Save rental profit** persists the amount and refreshes the estimate. Saved
amounts reopen automatically; **Cancel** dismisses an unsaved addition, and
**Remove rental profit** clears a saved amount and hides the form. Saving a blank
also clears it; zero remains an explicit zero. Save failures preserve the draft,
and failed loads prevent blank overwrites until a successful retry.

If needed, enable Income statements in the return settings to add the first
annual income amount. Saved rental profit keeps that tab accessible even when
employment statements are disabled. The amount is independent of salary, IFU,
stock and donation group switches. Saving or removing 4BA preserves 3VZ and an
unsaved draft in its separate form. The **Tax return fields** drawer includes
4BA using the application's whole-euro declaration rounding.

## Calculation

eftweb passes the saved amount to the existing
`TaxField.REAL_RENTAL_PROFIT_4BA` input. The integrated
`easyfrenchtax/rental_income.py` helper supplies taxable rental income; there
is no second profit calculation in the web application.

With only 4BA €10,000 and no deficits, taxable income and RFR are €10,000 and
ordinary rental social contributions are €1,720. The employment expense
deduction is not applied to rent. With other income present, the profit is added
to the progressive income-tax base. Ordinary unfurnished-rental social
contributions remain **17.2% throughout filing years 2021–2027**, including
2026/2027 when some investment and securities rates differ.

This input does not calculate a 2044 declaration or expose additional rental
regimes, rental deficits, foreign-income exceptions or deductible CSG. Existing
library rental branches remain available to library callers. 6QS remains a
separate future task.

## Storage and API

Apply normal database migrations before using this feature. The new nullable
decimal `tax_returns.box_4ba` defaults existing returns to unset. Property values
and past returns are not used to infer rental profit. The migration preserves
3VZ and existing statement/carryforward data.

`GET/PUT /api/tax-returns/<id>/annual-amounts` supports `box_3vz` and `box_4ba`:

```json
{"box_3vz": "2000.25", "box_4ba": "10000.00"}
```

PUT updates only supplied keys. Omitted sibling amounts are preserved, `null`
or an empty string clears an amount, and `{}` leaves both unchanged. Values
must be finite, nonnegative, below €10 billion and have at most two decimals.
Invalid multi-field updates change neither amount. Amounts serialize as decimal
strings or `null`, including in tax-return serialization.

Archived families and returns remain protected; missing returns return 404.
Unsupported fields, including 6QS, are rejected. The
[archived support snapshot](plans/archived/tax-support-gaps.md) describes earlier
coverage; this document records current 4BA support.

## Primary references

- [Official rental social contributions](https://www.impots.gouv.fr/particulier/questions/je-donne-un-bien-en-location-dois-je-payer-des-prelevements-sociaux).
- [2026 declaration notice and rental worksheet](https://www.impots.gouv.fr/sites/default/files/formulaires/2042/2026/2042_5477.pdf).
