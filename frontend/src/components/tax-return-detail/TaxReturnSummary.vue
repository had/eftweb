<script setup>
import { formatCurrency, formatNumber, formatPercent } from '@/lib/numberFormat.js'
import { computed, ref, useId } from 'vue'
import { ChevronDown } from 'lucide-vue-next'
import { TooltipProvider } from 'reka-ui'
import InfoTooltip from '@/components/InfoTooltip.vue'
import ProgressiveTaxRuler from '@/components/tax-return-detail/ProgressiveTaxRuler.vue'
import InvestmentTaxDetails from '@/components/tax-return-detail/InvestmentTaxDetails.vue'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

const props = defineProps({
  estimate: { type: Object, default: null },
  estimationLoading: Boolean,
  estimationError: { type: String, default: '' },
})
const detailsOpen = ref(false)
const detailsId = useId()

const formatAmount = formatCurrency
const formatRate = formatPercent
const fill = (amount, limit) => (limit > 0 ? Math.min(100, Math.max(0, (amount / limit) * 100)) : 0)
const colors = [
  'var(--chart-1)',
  'var(--chart-2)',
  'var(--chart-3)',
  'var(--chart-4)',
  'var(--chart-5)',
]
const metrics = computed(() => [
  { label: 'Net taxes', value: formatAmount(props.estimate?.net_taxes) },
  { label: 'Net social taxes', value: formatAmount(props.estimate?.net_social_taxes) },
  { label: 'Estimated RFR', value: formatAmount(props.estimate?.reference_fiscal_income) },
  {
    label: 'Parts fiscales',
    value:
      props.estimate?.household_shares == null
        ? '—'
        : formatNumber(props.estimate.household_shares),
  },
  { label: 'Marginal tax rate', value: formatRate(props.estimate?.marginal_tax_rate) },
  ...(props.estimate?.real_estate_fortune &&
  props.estimate.real_estate_fortune.status !== 'disabled'
    ? [
        {
          label: 'Estimated IFI',
          value:
            props.estimate.real_estate_fortune.status === 'ready'
              ? formatAmount(props.estimate.real_estate_fortune.estimated_ifi)
              : '—',
        },
      ]
    : []),
])
const progressive = computed(() => props.estimate?.progressive_tax)
</script>

<template>
  <Card class="mb-6 w-full">
    <CardHeader><CardTitle>Tax summary</CardTitle></CardHeader>
    <CardContent class="space-y-4" aria-live="polite" :aria-busy="estimationLoading">
      <p v-if="estimationError" class="text-sm text-destructive">{{ estimationError }}</p>
      <p
        v-if="!estimationLoading && estimate?.income_tax?.status === 'error'"
        role="alert"
        class="text-sm text-destructive"
      >
        Income tax: {{ estimate.income_tax.error }}
      </p>
      <p
        v-if="!estimationLoading && estimate?.real_estate_fortune?.status === 'error'"
        role="alert"
        class="text-sm text-destructive"
      >
        IFI: {{ estimate.real_estate_fortune.error }}
      </p>
      <div
        class="grid gap-4 sm:grid-cols-2"
        :class="metrics.length > 5 ? 'xl:grid-cols-6' : 'xl:grid-cols-5'"
      >
        <div v-for="metric in metrics" :key="metric.label">
          <p class="text-sm text-muted-foreground">{{ metric.label }}</p>
          <div
            v-if="estimationLoading"
            class="mt-1 h-7 w-28 animate-pulse rounded bg-muted"
            :aria-label="`Loading ${metric.label.toLowerCase()}`"
          />
          <p v-else class="mt-1 text-lg font-medium tabular-nums">{{ metric.value }}</p>
        </div>
      </div>
      <p
        v-if="!estimationLoading && estimate?.real_estate_fortune?.status === 'ready'"
        class="text-sm text-muted-foreground"
      >
        {{
          estimate.real_estate_fortune.provisional ? 'Provisional IFI estimate.' : 'IFI estimate.'
        }}
        Before income-based plafonnement and foreign IFI credits. See the IFI tab for the breakdown
        and limitations.
      </p>
      <p
        v-if="!estimationLoading && estimate?.real_estate_fortune?.status === 'unprepared'"
        class="text-sm text-muted-foreground"
      >
        Save a reviewed declaration in the IFI tab to calculate IFI.
      </p>
      <p class="text-sm text-muted-foreground">
        Partial estimate using supported statement fields only. Salary withholding and supplementary
        pension contributions are excluded.
      </p>
      <div
        v-if="estimate?.warnings?.length && !estimationLoading && !estimationError"
        class="rounded-md border p-3 text-sm"
        role="status"
      >
        <p class="font-medium">Partial estimate: excluded amounts and calculations</p>
        <ul class="mt-2 list-disc space-y-1 pl-5">
          <li v-for="(warning, index) in estimate.warnings" :key="index">{{ warning.message }}</li>
        </ul>
      </div>
      <div v-if="progressive && !estimationLoading && !estimationError" class="border-t pt-2">
        <div class="flex justify-center">
          <button
            type="button"
            :aria-expanded="detailsOpen"
            :aria-controls="detailsId"
            :aria-label="detailsOpen ? 'Hide calculation details' : 'Show calculation details'"
            class="inline-flex h-8 w-12 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            @click="detailsOpen = !detailsOpen"
          >
            <ChevronDown
              class="size-5 transition-transform duration-300 ease-in-out motion-reduce:transition-none"
              :class="{ 'rotate-180': detailsOpen }"
              aria-hidden="true"
            />
          </button>
        </div>
        <div
          :id="detailsId"
          :aria-hidden="!detailsOpen"
          :inert="!detailsOpen"
          class="grid transition-[grid-template-rows,opacity] duration-300 ease-in-out motion-reduce:transition-none"
          :class="detailsOpen ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0'"
        >
          <div class="min-h-0 overflow-hidden">
            <TooltipProvider :delay-duration="150">
              <div class="space-y-8 pt-4 pb-2">
                <InvestmentTaxDetails
                  v-if="estimate.investments"
                  :investments="estimate.investments"
                />
                <section aria-label="Progressive income tax" class="space-y-4">
                  <div class="flex flex-wrap items-start justify-between gap-2">
                    <div class="flex items-center gap-1">
                      <h3 class="text-sm font-semibold">Progressive income tax</h3>
                      <InfoTooltip label="About progressive income tax">
                        <p>
                          {{ formatAmount(progressive.taxable_income) }} subject to the scale ·
                          household thresholds for {{ estimate.household_shares }} parts
                        </p>
                        <p>
                          Filled colours show income in each band; the pale area is the unused part
                          of the current band. Scale tax is before family quotient capping,
                          investment taxes, reductions and credits. Totals are rounded by the
                          simulator.
                        </p>
                      </InfoTooltip>
                    </div>
                    <p class="text-sm font-medium tabular-nums">
                      Scale tax {{ formatAmount(progressive.scale_tax) }}
                    </p>
                  </div>
                  <ProgressiveTaxRuler
                    :bands="progressive.brackets"
                    :taxable-income="progressive.taxable_income"
                    :colors="colors"
                  />
                </section>

                <section aria-label="Donation buckets" class="space-y-4 border-t pt-6">
                  <div class="flex items-center gap-1">
                    <h3 class="text-sm font-semibold">Donation buckets</h3>
                    <InfoTooltip label="About donation buckets">
                      <p>
                        France and European aid share one 75% ceiling. Qualifying religious heritage
                        has a separate ceiling. Excess transfers to the general 66% bucket, limited
                        to 20% of taxable income.
                      </p>
                      <p>
                        Prior-year balances use the 66% capacity oldest first. Excess eligible
                        donations can carry forward for five years. Unused tax reduction due to
                        insufficient tax cannot.
                      </p>
                      <p>
                        Reductions apply only to progressive income tax, not flat-rate investment
                        tax. Donation reductions do not use the annual €10,000 fiscal-advantages
                        ceiling. Bases and the combined reduction are rounded to whole euros.
                      </p>
                    </InfoTooltip>
                  </div>
                  <div class="grid gap-6 lg:grid-cols-3">
                    <div
                      v-for="bucket in estimate.donation_buckets"
                      :key="bucket.id"
                      class="space-y-2"
                    >
                      <div class="flex flex-wrap justify-between gap-2 text-sm">
                        <h4 class="font-medium">
                          {{ bucket.label }} · {{ formatRate(bucket.rate) }}
                        </h4>
                        <span class="tabular-nums"
                          >{{ formatAmount(bucket.eligible) }} /
                          {{ formatAmount(bucket.limit) }}</span
                        >
                      </div>
                      <div
                        role="progressbar"
                        :aria-label="`${bucket.label} donation bucket`"
                        :aria-valuenow="fill(bucket.eligible, bucket.limit)"
                        aria-valuemin="0"
                        aria-valuemax="100"
                        :aria-valuetext="`${formatAmount(bucket.eligible)} eligible; ${formatAmount(bucket.limit)} limit`"
                        class="h-3 overflow-hidden rounded-full bg-muted"
                      >
                        <div
                          class="h-full rounded-full"
                          :style="{
                            width: `${fill(bucket.eligible, bucket.limit)}%`,
                            backgroundColor: bucket.rate === 0.75 ? colors[0] : colors[1],
                          }"
                        />
                      </div>
                      <p class="text-sm">
                        Calculated reduction before final rounding:
                        <span class="font-medium tabular-nums">{{
                          formatAmount(bucket.reduction)
                        }}</span>
                      </p>
                      <p v-if="bucket.overflow > 0" class="text-sm text-muted-foreground">
                        {{ formatAmount(bucket.overflow) }}
                        {{
                          bucket.rate === 0.75
                            ? 'transferred to the 66% bucket.'
                            : 'above this year’s income limit; see carryforward usage and expiry.'
                        }}
                      </p>
                    </div>
                  </div>
                  <div
                    v-if="estimate.donation_summary"
                    class="rounded-md bg-muted p-3 text-sm space-y-1"
                  >
                    <p>
                      Potential donation reduction:
                      {{ formatAmount(estimate.donation_summary.potential_reduction) }}
                    </p>
                    <p>
                      Applied against progressive tax:
                      {{ formatAmount(estimate.donation_summary.applied_reduction) }}
                    </p>
                    <p v-if="estimate.donation_summary.unused_reduction > 0">
                      {{ formatAmount(estimate.donation_summary.unused_reduction) }} unused due to
                      insufficient progressive tax; this is not refundable or carried forward.
                    </p>
                    <p v-if="estimate.donation_summary.political_excluded > 0">
                      {{ formatAmount(estimate.donation_summary.political_excluded) }} of party
                      donations exceeds the €15,000 household tax-base cap and is excluded without
                      carryforward.
                    </p>
                  </div>
                </section>

                <section
                  v-if="estimate.fiscal_advantages"
                  aria-label="Annual tax advantage ceiling"
                  class="space-y-3 border-t pt-6"
                >
                  <div class="flex flex-wrap justify-between gap-2 text-sm">
                    <div class="flex items-center gap-1">
                      <h3 class="font-semibold">Annual tax advantage ceiling</h3>
                      <InfoTooltip label="About the annual tax advantage ceiling">
                        <p>
                          Partial coverage: eligible expenses such as home services and childcare
                          are not collected yet, so tracked usage is currently zero. Donations do
                          not use this ceiling.
                        </p>
                        <p v-if="estimate.fiscal_advantages.excess > 0">
                          {{ formatAmount(estimate.fiscal_advantages.excess) }} exceeds the ceiling.
                        </p>
                      </InfoTooltip>
                    </div>
                    <span class="tabular-nums"
                      >{{ formatAmount(estimate.fiscal_advantages.used) }} /
                      {{ formatAmount(estimate.fiscal_advantages.limit) }}</span
                    >
                  </div>
                  <div
                    role="progressbar"
                    aria-label="Annual tax advantage ceiling"
                    :aria-valuenow="estimate.fiscal_advantages.used"
                    aria-valuemin="0"
                    :aria-valuemax="estimate.fiscal_advantages.limit"
                    class="h-3 overflow-hidden rounded-full bg-muted"
                  >
                    <div
                      class="h-full rounded-full bg-primary"
                      :style="{
                        width: `${fill(estimate.fiscal_advantages.used, estimate.fiscal_advantages.limit)}%`,
                      }"
                    />
                  </div>
                  <p class="text-sm tabular-nums">
                    {{
                      formatAmount(
                        estimate.fiscal_advantages.limit - estimate.fiscal_advantages.used,
                      )
                    }}
                    remaining within the tracked estimate.
                  </p>
                </section>
              </div>
            </TooltipProvider>
          </div>
        </div>
      </div>
    </CardContent>
  </Card>
</template>
