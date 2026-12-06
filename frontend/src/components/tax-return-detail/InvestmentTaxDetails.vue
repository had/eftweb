<script setup>
import { formatCurrency, formatPercent } from '@/lib/numberFormat.js'

defineProps({ investments: { type: Object, required: true } })
</script>

<template>
  <section aria-label="Investment and life-insurance calculations" class="space-y-4 border-t pt-6">
    <h3 class="text-sm font-semibold">Investments and life insurance</h3>
    <dl class="grid gap-3 text-sm sm:grid-cols-2">
      <div>
        <dt class="text-muted-foreground">Income taxed at 12.8%</dt>
        <dd class="tabular-nums">{{ formatCurrency(investments.pfu_income) }}</dd>
      </div>
      <div>
        <dt class="text-muted-foreground">Income added to the progressive scale</dt>
        <dd class="tabular-nums">{{ formatCurrency(investments.progressive_income) }}</dd>
      </div>
      <div>
        <dt class="text-muted-foreground">Shared life-insurance allowance</dt>
        <dd class="tabular-nums">{{ formatCurrency(investments.allowance.limit) }}</dd>
      </div>
      <div>
        <dt class="text-muted-foreground">Used by 2CH / 2DH</dt>
        <dd class="tabular-nums">
          {{ formatCurrency(investments.allowance.used_2ch) }} /
          {{ formatCurrency(investments.allowance.used_2dh) }}
        </dd>
      </div>
      <div>
        <dt class="text-muted-foreground">Allowance remaining</dt>
        <dd class="tabular-nums">{{ formatCurrency(investments.allowance.remaining) }}</dd>
      </div>
      <div>
        <dt class="text-muted-foreground">Refundable 2DH credit</dt>
        <dd class="tabular-nums">{{ formatCurrency(investments.life_insurance_credit) }}</dd>
      </div>
    </dl>
    <p class="text-sm text-muted-foreground">
      2CH uses the allowance first. 2DH was already finally taxed; its credit can produce a refund
      and does not use the €10,000 tax-advantage ceiling. The income-tax allowance does not reduce
      the social contribution base.
    </p>
    <table class="w-full text-left text-sm">
      <caption class="mb-2 text-left font-medium">
        Income still subject to social contributions
      </caption>
      <thead>
        <tr class="border-b">
          <th class="py-2 font-medium">Category</th>
          <th class="py-2 font-medium">Base</th>
          <th class="py-2 font-medium">Rate</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td class="py-2">Ordinary investments</td>
          <td class="tabular-nums">{{ formatCurrency(investments.social.ordinary_base) }}</td>
          <td>{{ formatPercent(investments.social.ordinary_rate) }}</td>
        </tr>
        <tr>
          <td class="py-2">Life insurance</td>
          <td class="tabular-nums">{{ formatCurrency(investments.social.life_insurance_base) }}</td>
          <td>{{ formatPercent(investments.social.life_insurance_rate) }}</td>
        </tr>
        <tr v-if="investments.social.unallocated_base > 0">
          <td class="py-2">Combined income at the same rate</td>
          <td class="tabular-nums">{{ formatCurrency(investments.social.unallocated_base) }}</td>
          <td>{{ formatPercent(investments.social.unallocated_rate) }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
