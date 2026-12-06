# Remaining tax-return codes: separate implementation plans

Agreed scope, split on 2026-12-05. Completed chunks are noted below; the other
documents describe future work.

Each row is one complete, separately reviewable implementation and commit.
Choose any row to implement without first completing another row. Keep its
engine changes, persistence, API, Vue UI, tests and documentation together.

| Chunk | Fields | Standalone result |
| --- | --- | --- |
| [Investments and life insurance (done)](archived/tax-return-investments-plan.md) | 2DC, 2CH, 2DH, 2YY, 2ZZ, 2DF; existing 2TR/2BH/2CK interactions | Calculate these IFU amounts, shared allowances, refunds and category-specific social contributions. |
| [Securities losses (done)](archived/tax-return-capital-losses-plan.md) | 3VH and the resulting 3VG | Enter and use manual loss balances by year, with remaining/expiring amounts. |
| [Already-taxed property gains (done)](archived/tax-return-property-gains-plan.md) | 3VZ | Enter the annual amount and include it in RFR without taxing it again. |
| [Net rental profit (done)](archived/tax-return-rental-profit-plan.md) | 4BA | Wire an annual net-profit input into the existing rental calculation. |
| [Pension reporting](tax-return-pension-reporting-plan.md) | 6QS | Capture the explicit reporting amount and explain its future purpose. |

The investment fields form one group because 2CH and 2DH share an allowance,
and the paid-social-contribution markers overlap ordinary investments and
life insurance. Splitting those calculations into separate unfinished commits
would leave some entered combinations incorrectly taxed.

## Shared decisions

- Support **filing years 2021–2027**, corresponding to income years 2020–2026.
  A filing-year return generally reports the preceding calendar year's income.
  Use the actual filing year for rules, not a fallback parameter year.
- Keep tax rules in the integrated `easyfrenchtax/` package and preserve its
  existing import paths. Use Vue for the UI, backed by the current Flask API.
- All **8xx** codes, **2TT**, **2CG**, deductible CSG and the optional progressive
  election remain outside this task. Mandatory progressive treatment of 2CH
  and 2YY is part of the investment chunk. Pension ceiling calculations,
  automatic links between returns, full contract tracking, new rental-deficit
  inputs and high-income contribution calculations are also excluded.
- Keep estimates partial where support is incomplete. The investment chunk
  owns the specific warnings for populated 2TT/2CG and any social component
  that cannot be calculated reliably. The other chunks need not introduce
  that infrastructure before delivering their own supported fields.
- Preserve existing data, archive protections, monetary validation and
  statement-group behavior. Do not silently reinterpret generic pension
  contributions or infer historical balances from other returns.
- Each implementation updates its relevant tax-rule documentation and plan
  status. Preserve [the archived support snapshot](archived/tax-support-gaps.md)
  as historical context. Keep README focused on setup and configuration.

## How the chunks remain independent

**Annual amounts.** The annual amounts GET/PUT API now supports 3VZ and 4BA,
with separate opt-in forms inside Income statements. The 6QS chunk can extend
the annual API with its own nullable column, payload key and UI field. No chunk
requires placeholder fields for an unimplemented sibling. Updates preserve
sibling values when their keys are omitted; annual amounts are independent
of salary, investment and stock statement toggles.

**Social contributions.** The investment chunk changes investment bases/rates;
the securities-loss chunk changes the securities base/rate. Neither may replace
a global rate and accidentally change rents, life insurance or employee-share
contributions owned by another calculation. Reuse an existing helper if one
exists when implementing a chunk; a new shared-framework commit is unnecessary.

**Migrations.** Each chunk adds only its own schema changes and defaults old
records to unset inputs or empty balances. Base the migration on the actual
repository head when the chunk is implemented, rather than a migration promised
by another plan. Resolve migration-head conflicts if implementations are merged
in a different order.

**Verification.** Each chunk includes focused calculation/API tests, data
preservation checks and the relevant UI flow. Run the existing backend suite,
frontend tests/build and applicable lint checks before considering that chunk
ready for review. No tests or implementation are performed by this planning-only
change.

## Existing context

[tax-support-gaps.md](archived/tax-support-gaps.md) is the older support snapshot, not an
instruction to expand this agreed list. The individual plans carry the relevant
official sources and concrete acceptance cases. The investment plan explicitly
records the completed official-calculation check for the 2CH RFR treatment.
The investment, securities-loss, 3VZ and 4BA chunks are implemented; 6QS remains
deferred. See [current investment support](../investments.md),
[current securities-loss support](../capital-losses.md) and
[current 3VZ support](../property-gains.md) and
[current 4BA support](../rental-profit.md); the archived snapshot is retained as
historical context.
