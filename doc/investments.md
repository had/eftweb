# Investment and life-insurance estimates

Supported filing years are **2021–2027**, covering income years 2020–2026.
Rules live in `easyfrenchtax/investment_income.py`; the simulator coordinates
income, reductions and credits. eftweb preserves each IFU until paid-social
overlaps are resolved and then applies household income-tax rules.

## Included boxes

| Box | Treatment |
| --- | --- |
| 2TR | Existing interest taxed at 12.8%. |
| 2DC | Gross dividends taxed at 12.8%, with no optional 40% allowance. |
| 2ZZ | Ordinary life-insurance proceeds taxed at 12.8%. |
| 2CH | Mandatory progressive income after the shared life allowance. |
| 2YY | Mandatory progressive income, without the eight-year allowance. |
| 2DH | Already finally taxed; gross RFR inclusion and a possible refundable allowance credit. No fresh income/social charge. |
| 2BH | Paid-social overlap covering ordinary investments and/or 2ZZ. |
| 2DF | Covered 2CH/2YY income already socially taxed; no deductible CSG calculation. |
| 2CK | Existing refundable non-final withholding credit. |

Optional 2OP, deductible CSG, exceptional contracts, 2TT and 2CG remain
unsupported. Retirement reporting, rental/property inputs and securities-loss
carryforwards remain separate [implementation chunks](plans/tax-return-codes-plan.md).

## Allowance and refunds

The allowance is €4,600 for separate filing or €9,200 for joint filing, once
across all IFUs. 2CH uses it before 2DH:

```text
progressive addition = 2YY + max(2CH - allowance, 0)
2DH credit = 7.5% × min(2DH, max(allowance - 2CH, 0))
```

The 2DH credit rounds to whole euros, is refundable, and is outside the €10,000
tax-advantage cap. It does not duplicate 2CK. Life-insurance RFR is net 2CH after
its allowance plus gross 2YY, 2DH and 2ZZ. Dividends and interest enter RFR gross.
Salary expense deductions are capped at actual salary, so investment-only
returns do not acquire a fictitious salary deduction.

## Social contributions and allocation

| Filing years | Ordinary investments assessed through return | Ordinary life insurance |
| --- | --- | --- |
| 2021–2025 | 17.2% | 17.2% |
| 2026–2027 | 18.6% | 17.2% |

Rental and employee-share calculations keep their previous behavior. Ordinary
securities rates and loss carryforwards are now covered by the separate
[securities-loss implementation](capital-losses.md). The income-tax allowance
does not reduce the gross social base, and 2DH stays outside fresh assessments.

For `B = 2TR + 2DC`, `L = 2ZZ` and `H = 2BH`, the life share lies between
`max(0, H - B)` and `min(H, L)`. Equal bounds determine it automatically. If the
bounds and rates differ, the form shows **Of 2BH, amount relating to life-insurance
proceeds**. Enter income, not contributions paid; explicit zero is valid.
This helper is not a declaration box and stays out of the tax-return-fields drawer.
At equal rates, an unknown split can remain unallocated and use a combined base.
Inferred splits never overwrite the source input.

Missing required allocations or contradictory markers within fully supported
IFUs stop the income-tax calculation with an actionable error. The shared
estimation endpoint reports this in `income_tax.status/error`, while an independent
IFI result remains available. Source amounts remain saveable for correction.
2DF removes covered social income once, without another income
entry or a CSG deduction.

## Partial estimates

Nonzero 2TT/2CG generate warnings identifying the code, amount, IFU and affected
calculation. 2TT income is omitted from income tax/RFR. If deferred inputs make
an IFU's social component uncertain, omit that component explicitly while
keeping supported income and unaffected statements. Never silently clamp an
overlap or charge already-paid social contributions again because 2CG is deferred.

Disabling investment statements excludes their calculations and warnings while
preserving saved IFUs. Migration adds nullable 2CH/allocation columns without
changing existing amounts or inventing splits. Apply the normal database
migrations before starting the updated backend.

## Completed official RFR check

On **2026-12-06**, the anonymous
[official 2026 calculator](https://simulateur-ir-ifi.impots.gouv.fr/calcul_impot/2026/complet/)
was run with synthetic inputs: single, metropolitan France, born 1980, no
dependants, no salary, 2OP unchecked, all amounts blank except **2CH €3,000,
2DH €4,000 and 2DF €3,000**.

The result reported **RFR €4,000**, **net taxable income €0**, **net income tax
−€120**, **refund €120**, and no social assessment. Thus the 2CH allowance is not
added back to RFR, while 2DH enters gross and generates its refundable credit.
`tests/test_investments.py` preserves this reference. The result URL is generated
from submitted form data; the synthetic inputs above make it repeatable.

## Sources

- [Capital income and assessed social rates](https://simulateur-ir-ifi.impots.gouv.fr/calcul_impot/2026/aides/capitaux_mobiliers.htm).
- [Allowance priority and refundable credit](https://bofip.impots.gouv.fr/bofip/3951-PGP.html/identifiant=BOI-RPPM-RCM-20-10-20-50-20220630).
- [Ordinary life-insurance social contributions](https://www.impots.gouv.fr/particulier/lassurance-vie-et-le-pea-0).
- [2026 declaration notice and worksheet](https://www.impots.gouv.fr/sites/default/files/formulaires/2042/2026/2042_5477.pdf).
- [RFR statute](https://www.legifrance.gouv.fr/loda/article_lc/LEGIARTI000044989260/2022-01-07).
