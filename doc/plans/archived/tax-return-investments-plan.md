# Investments and life insurance: 2DC, 2CH, 2DH, 2YY, 2ZZ and 2DF

STATUS: DONE

Implemented 2026-12-06. See [rules and the completed official RFR check](../investments.md).
The other split-plan chunks remain deferred.

## Outcome and independence

Implement this IFU group as one complete change in easyfrenchtax and eftweb.
It can be reviewed and committed without the securities-loss, rental, property
gain or pension chunks. See [the split-plan index](tax-return-codes-plan.md).

Keep these fields together: 2CH/2DH share a household allowance, while 2BH/2DF
identify overlapping income already subject to social contributions. Preserve
the existing 2TR and refundable 2CK behavior.

Support filing years **2021–2027** (income years 2020–2026). Exclude 2TT, 2CG,
deductible CSG, optional 2OP, 8xx, full contract tracking, exceptional contract
schemes and companion boxes 2VV/2WW. Populated deferred fields produce the
specific partial-estimate behavior described below, rather than new support.

## Current code and implementation surface

- `easyfrenchtax/tax_simulator.py` currently taxes 2TR, subtracts 2BH from its
  social base and offsets 2CK. Add the new fields and focused investment/life
  insurance helpers; keep the simulator as coordinator and existing imports.
- `app/family/ifu_fields.py` and `app/family/models.py` already describe and save
  2DC/2DH/2YY/2ZZ/2DF. Add nullable decimal **2CH** and an optional **life-insurance
  share of 2BH** to persistence, serialization, validation and form metadata.
- Extend `app/service/tax_service.py` to pass the new amounts and preserve each
  IFU until social overlaps are resolved by easyfrenchtax helpers. Do not first
  aggregate away information needed to allocate 2BH.
- Extend the existing IFU Vue form and investment listing, and show allowance,
  refund, social-base and warning details in the estimate. No new annual-amounts
  card or endpoint is required for this chunk.

## Income tax and shared allowance

Aggregate gross tax-box amounts across the household before applying the
allowance. Let `A` be €4,600 for separate filing or €9,200 for joint filing:

```text
progressive income added = 2YY + max(2CH - A, 0)
allowance left for 2DH = max(A - 2CH, 0)
refundable 2DH credit = 7.5% × min(2DH, allowance left for 2DH)
PFU income = existing 2TR + 2DC + 2ZZ
PFU income tax = 12.8% × PFU income
```

2CH and 2YY use the progressive scale by mandatory treatment, even though the
optional global election is excluded. No 40% dividend allowance applies to 2DC
under the agreed PFU treatment. Do not charge income tax again on 2DH: it was
finally taxed when paid. Its allowance credit is refundable, outside the
€10,000 tax-incentive cap, and must not be limited to remaining tax liability.
Continue treating 2CK as refundable non-final withholding, without counting it
twice or confusing it with 2DH's already-final withholding.

Calculate investment income before taxable income, RFR, progressive tax and
donation limits. Apply refundable credits at the appropriate final stage.
Reuse the existing tax-rounding conventions.

## Social contributions and 2BH allocation

Keep ordinary investment and ordinary assurance-vie bases distinct:

| Filing years | Income years | Ordinary investments assessed through return | Ordinary assurance-vie |
| --- | --- | --- | --- |
| 2021–2025 | 2020–2024 | 17.2% | 17.2% |
| 2026–2027 | 2025–2026 | 18.6% | 17.2% |

2DH stays outside fresh social assessments. For a fully supported IFU, define:

```text
B = 2TR + 2DC
L = 2ZZ
H = 2BH
lower life share = max(0, H - B)
upper life share = min(H, L)
```

Infer the life share `x` when the bounds agree. Otherwise show **“Of 2BH, amount
relating to life-insurance proceeds”** and require it only when the unknown
allocation changes the result. Preserve an explicit zero separately from an
unset value. Do not save an inferred split as user-supplied data. When rates
are equal, an unknown split need not block the combined social calculation.

```text
ordinary unpaid base = B - (H - x)
life unpaid base = 2CH + 2YY + L - 2DF - x
```

In this limited scope, 2DF covers already-paid mandatory-scale life proceeds.
It is a marker, not extra income or a deductible-CSG calculation. The income-tax
allowance never reduces the gross social base. Validate nonnegative amounts,
allocation bounds and marker coverage for fully supported inputs; do not
silently clamp inconsistent markers. Leave rental and employee-share treatment
unchanged and do not implement securities-loss changes in this chunk.

## Partial estimates and invalid input

- Nonzero included 2TT/2CG amounts produce structured warnings naming the code,
  amount, statement and affected calculation. Disabled IFUs do not contribute
  calculations or warnings, but their saved data remains intact.
- Continue computing supported income-tax/RFR components and unaffected IFUs.
  If a deferred input prevents a reliable social allocation, omit that IFU's
  uncertain social component from the supported subtotal and name the omission.
  Keep known social components, including unrelated rents and securities.
- Do not reject an otherwise valid IFU merely because 2BH also covers deferred
  income. Do not blindly ignore 2CG and charge already-paid social contributions
  again. No guessed allocation or numerical lower-bound calculation is needed.
- Missing required allocations or contradictory markers within fully supported
  inputs produce an actionable estimation error. Source amounts remain saveable
  for later correction. Clear stale results after errors.

## Completed RFR reference check

The implemented addition from these new boxes is:

```text
max(2CH - A, 0) + 2YY + 2DH + 2ZZ + 2DC
```

2TR already contributes. 2DH enters gross, even when its credit refunds all
final withholding. The proposed treatment keeps 2CH net of its allowance:
that allowance is absent from the statutory list of RFR addbacks. This is a
well-supported statutory interpretation, corroborated by older DGFiP source;
a current official calculator result was observed on 2026-12-06. With a single
filer, 2CH €3,000, 2DH €4,000 and 2DF €3,000 it reported RFR €4,000,
taxable income €0 and refund €120. The check is complete and covered by a
regression test; [the rule documentation](../investments.md) records the inputs.

Retain the recorded reference inputs and result when updating future rules.
This verification belongs only to the investment chunk.

## Complete implementation and validation

1. Complete the RFR check and capture historical rule references/cases.
2. Implement pure investment helpers and simulator integration, including shared
   allowances, refundable credits, separate social bases and IFU validation.
3. Add the IFU migration, API/model changes and estimation-service wiring. Old
   records retain existing amounts; new fields default to unset. Preserve archive
   protections and existing monetary precision rules.
4. Wire Vue fields, conditional allocation, summaries and specific partial
   warnings. Preserve existing response keys and add structured calculation data.
5. Test, document the rules and update only the relevant support-gap entries.

| Case | Expected behavior |
| --- | --- |
| Single: 2CH €3,000, 2DH €4,000 | €0 progressive addition; €120 refundable credit |
| Single: 2CH €6,000, 2DH €4,000 | €1,400 progressive addition; no 2DH credit |
| Joint: 2DH across several IFUs | One €9,200 allowance for the household |
| 2DH only | Gross RFR inclusion; no fresh social/income charge; credit may create refund |
| 2CH below allowance, social unpaid | Income-tax allowance applies; social base remains gross |
| 2DC or 2ZZ with 2CK | 12.8% PFU, correct RFR and refundable withholding offset |
| Filing 2026: €1,000 each of 2TR/2ZZ/2BH | Require the life share; each endpoint uses its category rate |
| Same mixture in filing 2025 | No split required solely to distinguish equal rates |
| 2DF | Covered social income removed once; no extra income or CSG deduction |
| Deferred fields affect a social overlap | Specific warning and omitted component; other results remain available |

Cover all seven filing years, allowance boundaries, null versus zero, multiple
IFUs, disabled groups, invalid markers, archive protections and migration
round trips. Run backend tests, frontend tests/build and applicable lint checks.

## Primary references

- [Capital-income rules and 2026 assessed social rates](https://simulateur-ir-ifi.impots.gouv.fr/calcul_impot/2026/aides/capitaux_mobiliers.htm).
- [Life-insurance allowance order and credit](https://bofip.impots.gouv.fr/bofip/3951-PGP.html/identifiant=BOI-RPPM-RCM-20-10-20-50-20220630).
- [Assurance-vie social contributions](https://www.impots.gouv.fr/particulier/lassurance-vie-et-le-pea-0).
- [2026 declaration notice and worksheet](https://www.impots.gouv.fr/sites/default/files/formulaires/2042/2026/2042_5477.pdf).
- [RFR statute](https://www.legifrance.gouv.fr/loda/article_lc/LEGIARTI000044989260/2022-01-07), [official explanation of enumerated addbacks](https://bofip.impots.gouv.fr/bofip/15095-PGP.html/identifiant=BOI-IR-CDHR-10-20260630).
- [Older DGFiP calculation source corroborating the RFR reading](https://github.com/etalab/calculette-impots-m-source-code/blob/master/sources-utf8/sourcesm2015m_4_6/chap-82.m).
