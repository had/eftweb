<script setup>
import { computed } from 'vue'
import { carryforwardSummary, donationPeriod } from '@/lib/donations.js'
import { formatCurrency } from '@/lib/numberFormat.js'
import { Pencil, Trash2 } from 'lucide-vue-next'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

const props = defineProps({
  statements: {
    type: Array,
    required: true,
  },
  donationTypes: {
    type: Array,
    required: true,
  },
  filingYear: { type: Number, required: true },
  carryforwards: { type: Array, default: () => [] },
  estimate: { type: Object, default: null },
  carryforwardOpen: Boolean,
})

defineEmits(['add', 'edit', 'delete', 'carryforward'])

const summary = computed(() =>
  carryforwardSummary(props.filingYear, props.estimate?.donation_carryforwards),
)
const hasOpeningCarryforwards = computed(
  () =>
    props.carryforwards.some((balance) => Number(balance.amount) > 0) || summary.value?.hasOpening,
)
const hasCarryforwards = computed(
  () => hasOpeningCarryforwards.value || summary.value?.hasCarryforwards,
)

const donationTypeFor = (statement) =>
  props.donationTypes.find((type) => type.code === statement.donation_type)
const periodFor = (statement) =>
  donationPeriod(donationTypeFor(statement), statement.payment_period)
const formatAmount = (amount) => (amount == null ? '—' : formatCurrency(amount))
</script>

<template>
  <Card class="w-full">
    <CardHeader class="flex flex-row flex-wrap items-center justify-between gap-4">
      <CardTitle>Donation statements</CardTitle>
      <div class="flex flex-wrap gap-2">
        <Button
          variant="outline"
          :disabled="!donationTypes.length"
          :aria-expanded="carryforwardOpen"
          aria-controls="donation-carryforwards"
          @click="$emit('carryforward')"
          >{{ hasOpeningCarryforwards ? 'Edit carryforward' : 'Add carryforward' }}</Button
        >
        <Button :disabled="!donationTypes.length" @click="$emit('add')"
          >Add donation statement</Button
        >
      </div>
    </CardHeader>
    <CardContent>
      <div
        v-if="hasCarryforwards"
        class="mb-4 rounded-md bg-muted p-3 text-sm"
        aria-label="Carryforward summary"
      >
        <dl class="flex flex-wrap gap-x-8 gap-y-3">
          <div>
            <dt class="text-muted-foreground">Carryforwards used this year</dt>
            <dd class="font-medium tabular-nums">{{ formatAmount(summary?.used) }}</dd>
          </div>
          <div>
            <dt class="text-muted-foreground">Remaining for next year</dt>
            <dd class="font-medium tabular-nums">{{ formatAmount(summary?.remaining) }}</dd>
          </div>
          <div v-if="summary?.expiring > 0">
            <dt class="text-muted-foreground">Expiring unused</dt>
            <dd class="font-medium tabular-nums">{{ formatAmount(summary.expiring) }}</dd>
          </div>
        </dl>
        <p v-if="!summary" class="mt-2 text-muted-foreground">
          Usage is unavailable until the tax estimate loads.
        </p>
      </div>
      <div v-if="statements.length === 0" class="text-sm text-muted-foreground">
        No donation statements added yet.
      </div>
      <div v-else class="overflow-x-auto">
        <table class="w-full border-collapse text-left text-sm">
          <thead>
            <tr class="border-b">
              <th class="p-3 font-medium">Name</th>
              <th class="p-3 font-medium">Type</th>
              <th class="p-3 font-medium">Amount</th>
              <th class="p-3 font-medium">Tax reduction / box</th>
              <th class="p-3"><span class="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="statement in statements" :key="statement.id" class="border-b last:border-0">
              <td class="p-3">{{ statement.name }}</td>
              <td class="p-3">
                {{ donationTypeFor(statement)?.label || statement.donation_type }}
              </td>
              <td class="p-3 whitespace-nowrap">{{ formatAmount(statement.amount) }}</td>
              <td class="p-3 text-muted-foreground">
                <template v-if="periodFor(statement)">
                  {{ periodFor(statement).tax_reduction }} ·
                  {{ periodFor(statement).tax_return_box || 'Box awaiting publication' }}
                </template>
                <span v-else>Rules unavailable</span>
                <span v-if="donationTypeFor(statement)?.periods.length > 1" class="block text-xs">{{
                  periodFor(statement)?.label
                }}</span>
              </td>
              <td class="p-3">
                <span class="flex justify-end gap-1"
                  ><Button
                    variant="ghost"
                    size="icon"
                    aria-label="Edit donation statement"
                    :disabled="!donationTypes.length"
                    @click="$emit('edit', statement)"
                    ><Pencil class="h-4 w-4" /></Button
                  ><Button
                    variant="ghost"
                    size="icon"
                    class="text-destructive"
                    aria-label="Delete donation statement"
                    @click="$emit('delete', statement)"
                    ><Trash2 class="h-4 w-4" /></Button
                ></span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </CardContent>
  </Card>
</template>
