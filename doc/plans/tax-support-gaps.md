# Tax support gaps

Snapshot: 2026-11-28.

This planning reference lists tax inputs available in the Vue tax-return UI
whose treatment is missing or incomplete in the integrated `easyfrenchtax`
engine and eftweb's estimation service. It records current implementation
behavior without assigning priorities or specifying future tax rules.

## Inputs excluded from estimates

These 13 inputs are saved but are not passed to the tax engine by the current
estimation service.

| Area | Element | Tax box | Current support | Missing behavior |
| --- | --- | --- | --- | --- |
| Employment | Income tax withheld | — | Saved; excluded from estimates | Account for salary tax already withheld when calculating the remaining balance. |
| Employment | Supplementary pension contributions | — | Saved; excluded from estimates | Clarify the contribution type and map it to the appropriate tax treatment; see the pension note below. |
| Donations | Preservation of religious heritage | 7UJ | Saved; no engine input or calculation | Calculate the corresponding donation reduction and limits. |
| Donations | European organizations helping people in need | 7VA | Saved; no engine input or calculation | Calculate the corresponding donation reduction and limits. |
| Donations | European public-interest organizations | 7VC | Saved; no engine input or calculation | Calculate the corresponding donation reduction and limits. |
| Donations | Political party donations and membership contributions | 7UH | Saved; no engine input or calculation | Calculate the corresponding reduction and contribution limits. |
| Investments | Participatory-loan and minibond interest | 2TT | Saved; no engine input or calculation | Include this interest in the relevant income and tax calculations. |
| Investments | Dividends eligible for the 40% allowance when the progressive scale is selected | 2DC | Saved; no engine input or calculation | Calculate dividend taxation, including treatment under the progressive option. |
| Investments | Income already subject to social contributions, without deductible CSG | 2CG | Saved; no engine input or calculation | Account for social contributions already paid on the relevant income. |
| Investments | Other income already subject to social contributions, with deductible CSG | 2DF | Saved; no engine input or calculation | Account for contributions already paid and deductible CSG. |
| Life insurance | Proceeds subject to 7.5% final withholding | 2DH | Saved; no engine input or calculation | Calculate the corresponding life-insurance treatment. |
| Life insurance | Proceeds from contracts under eight years, for contributions made before 27 September 2017 | 2YY | Saved; no engine input or calculation | Calculate the corresponding life-insurance treatment. |
| Life insurance | Proceeds from contracts under eight years, for contributions made from 27 September 2017 | 2ZZ | Saved; no engine input or calculation | Calculate the corresponding life-insurance treatment. |

## Partially supported inputs

| Area | Element | Tax box | Current support | Missing behavior |
| --- | --- | --- | --- | --- |
| Stocks | Capital losses | 3VH | Partial support: eftweb nets reported gains and losses across sources within a return, then passes any remaining loss to the engine as 3VH. | The engine does not use 3VH in its calculations; loss carryforwards and their later use are not managed. |
| Investments | Income already subject to social contributions, with deductible CSG when the progressive scale is selected | 2BH | Partial support: the engine subtracts 2BH from investment income when calculating the social-contribution base. | Deductible CSG and the progressive-tax option are not implemented. |

## Pension clarification

The engine already accepts PER payments through **6NS/6NT** and deducts them
from taxable income, although deduction capping remains unimplemented. The
Vue income statement's **Supplementary pension contributions** field has no
tax-box mapping and is excluded from estimates. Its intended meaning must be
established before connecting it to PER inputs or implementing another pension
treatment; not all pension deductions are unsupported.

## Source references

- UI inputs: [employment form](../../frontend/src/components/IncomeStatementFormModal.vue),
  [IFU fields](../../app/family/ifu_fields.py),
  [donation types](../../app/family/donation_types.py), and
  [stock gain/loss entry](../../frontend/src/components/tax-return-detail/StockTaxSection.vue).
- Included and excluded fields: [estimation service](../../app/service/tax_service.py)
  and its [aggregation tests](../../tests/test_tax_service.py).
- Partial capital-loss support: [stock statement aggregation](../../app/service/stock_tax.py).
- Engine behavior: [tax simulator](../../easyfrenchtax/tax_simulator.py), especially
  `TaxField`, `compute_taxable_income`, `compute_flat_rate_taxes`,
  `compute_capital_taxes`, and `compute_social_taxes`.
