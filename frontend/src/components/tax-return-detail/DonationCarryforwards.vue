<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import axios from 'axios'
import { formatCurrency } from '@/lib/numberFormat.js'
import { carryforwardPayload, carryforwardRows } from '@/lib/donations.js'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

const props = defineProps({
  taxReturnId: { type: Number, required: true },
  filingYear: { type: Number, required: true },
  estimate: { type: Object, default: null },
})
const emit = defineEmits(['changed', 'loaded', 'done'])
const rows = ref([])
const loading = ref(false)
const loaded = ref(false)
const error = ref('')
let generation = 0
onBeforeUnmount(() => {
  generation += 1
})
watch(
  () => [props.taxReturnId, props.filingYear],
  async () => {
    const current = ++generation
    loading.value = true
    loaded.value = false
    error.value = ''
    rows.value = carryforwardRows(props.filingYear)
    try {
      const { data } = await axios.get(
        `/api/tax-returns/${props.taxReturnId}/donation-carryforwards`,
      )
      if (current === generation) {
        rows.value = carryforwardRows(props.filingYear, data)
        loaded.value = true
        emit('loaded', data)
      }
    } catch (requestError) {
      if (current === generation)
        error.value =
          requestError.response?.data?.error || 'Could not load carryforwards. Reload to retry.'
    } finally {
      if (current === generation) loading.value = false
    }
  },
  { immediate: true },
)

const save = async () => {
  if (loading.value || !loaded.value) return
  const current = generation
  error.value = ''
  loading.value = true
  const payload = carryforwardPayload(rows.value)
  try {
    await axios.put(`/api/tax-returns/${props.taxReturnId}/donation-carryforwards`, payload)
    if (current === generation) {
      emit('loaded', payload)
      emit('changed')
      emit('done')
    }
  } catch (requestError) {
    if (current === generation)
      error.value = requestError.response?.data?.error || 'Could not save carryforwards.'
  } finally {
    if (current === generation) loading.value = false
  }
}
</script>

<template>
  <Card class="mt-4">
    <CardHeader class="flex flex-row items-center justify-between gap-4">
      <CardTitle>Donation carryforwards</CardTitle>
      <Button type="submit" form="donation-carryforward-form" :disabled="loading || !loaded">{{
        loading && loaded ? 'Saving…' : 'Done'
      }}</Button>
    </CardHeader>
    <CardContent class="space-y-4">
      <p class="text-sm text-muted-foreground">
        Filing year {{ filingYear }} covers donations paid in {{ filingYear - 1 }}. Enter unused
        eligible donation amounts from previous years, not tax reductions. Oldest balances are used
        first. Other tax returns are not read or updated automatically.
      </p>
      <form id="donation-carryforward-form" class="space-y-4" @submit.prevent="save">
        <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div v-for="row in rows" :key="row.origin_income_year" class="space-y-2">
            <Label :for="`donation-report-${row.origin_income_year}`"
              >Paid in {{ row.origin_income_year }}</Label
            >
            <Input
              :id="`donation-report-${row.origin_income_year}`"
              v-model="row.amount"
              type="number"
              min="0"
              step="0.01"
              :disabled="loading"
            />
          </div>
        </div>
      </form>
      <p v-if="error" class="text-sm text-destructive" role="alert">{{ error }}</p>
      <div v-if="estimate?.donation_carryforwards" class="overflow-x-auto">
        <table class="w-full text-left text-sm">
          <caption class="mb-2 text-left text-muted-foreground">
            Estimated usage and balances to enter manually next year
          </caption>
          <thead>
            <tr class="border-b">
              <th class="p-2">Payment year</th>
              <th class="p-2">Eligible amount</th>
              <th class="p-2">Used</th>
              <th class="p-2">Remaining</th>
              <th class="p-2">Expiring unused</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="balance in estimate.donation_carryforwards"
              :key="balance.origin_income_year"
              class="border-b last:border-0"
            >
              <th class="p-2 font-normal">
                {{ balance.origin_income_year
                }}{{ balance.origin_income_year === filingYear - 1 ? ' (current)' : '' }}
              </th>
              <td class="p-2">{{ formatCurrency(balance.opening) }}</td>
              <td class="p-2">{{ formatCurrency(balance.consumed) }}</td>
              <td class="p-2">{{ formatCurrency(balance.remaining) }}</td>
              <td class="p-2">{{ formatCurrency(balance.expiring) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </CardContent>
  </Card>
</template>
