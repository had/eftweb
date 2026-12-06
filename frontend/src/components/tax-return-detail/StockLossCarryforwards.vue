<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import axios from 'axios'
import { formatCurrency } from '@/lib/numberFormat.js'
import { capitalLossRows, capitalLossPayload } from '@/lib/capitalLosses.js'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

const props = defineProps({
  taxReturnId: { type: Number, required: true },
  filingYear: { type: Number, required: true },
  calculation: { type: Object, default: null },
})
const emit = defineEmits(['loaded', 'changed', 'done'])
const rows = ref([])
const loading = ref(false)
const loaded = ref(false)
const error = ref('')
let generation = 0
onBeforeUnmount(() => {
  generation += 1
})

const load = async () => {
  const current = ++generation
  loading.value = true
  loaded.value = false
  error.value = ''
  rows.value = capitalLossRows(props.filingYear)
  try {
    const { data } = await axios.get(
      `/api/tax-returns/${props.taxReturnId}/capital-loss-carryforwards`,
    )
    if (current !== generation) return
    rows.value = capitalLossRows(props.filingYear, data)
    loaded.value = true
    emit('loaded', data)
  } catch (requestError) {
    if (current === generation)
      error.value = requestError.response?.data?.error || 'Could not load securities loss balances.'
  } finally {
    if (current === generation) loading.value = false
  }
}
watch(() => [props.taxReturnId, props.filingYear], load, { immediate: true })

const save = async () => {
  if (loading.value || !loaded.value) return
  const current = generation
  error.value = ''
  loading.value = true
  try {
    const { data } = await axios.put(
      `/api/tax-returns/${props.taxReturnId}/capital-loss-carryforwards`,
      capitalLossPayload(rows.value),
    )
    if (current !== generation) return
    rows.value = capitalLossRows(props.filingYear, data)
    emit('loaded', data)
    emit('changed')
    emit('done')
  } catch (requestError) {
    if (current === generation)
      error.value = requestError.response?.data?.error || 'Could not save securities loss balances.'
  } finally {
    if (current === generation) loading.value = false
  }
}
</script>

<template>
  <Card :aria-busy="loading">
    <CardHeader class="flex flex-row items-center justify-between gap-4">
      <CardTitle>Stock-loss carryforwards</CardTitle>
      <Button type="submit" form="stock-loss-carryforward-form" :disabled="loading || !loaded">{{
        loading && loaded ? 'Saving…' : 'Done'
      }}</Button>
    </CardHeader>
    <CardContent class="space-y-4">
      <p class="text-sm text-muted-foreground">
        Filing year {{ filingYear }} covers income earned in {{ filingYear - 1 }}. Enter unused
        securities losses by the income year in which they arose. Current-year losses are used
        first, then the oldest opening losses. Other returns are not read or updated automatically.
      </p>
      <form id="stock-loss-carryforward-form" @submit.prevent="save">
        <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div v-for="row in rows" :key="row.origin_income_year" class="space-y-2">
            <Label :for="`stock-loss-${row.origin_income_year}`"
              >Loss from {{ row.origin_income_year }}</Label
            >
            <Input
              :id="`stock-loss-${row.origin_income_year}`"
              v-model="row.amount"
              type="number"
              min="0"
              step="0.01"
              :disabled="loading"
            />
            <p class="text-xs text-muted-foreground">
              Last usable income year: {{ row.origin_income_year + 10 }}
            </p>
          </div>
        </div>
      </form>
      <p v-if="error" class="text-sm text-destructive" role="alert">{{ error }}</p>
      <Button v-if="!loaded && !loading" variant="outline" @click="load"
        >Retry loading balances</Button
      >
      <div v-if="calculation?.carryforwards?.length" class="overflow-x-auto">
        <table class="w-full text-left text-sm">
          <caption class="mb-2 text-left text-muted-foreground">
            Usage from saved inputs; closing balances must be entered manually next year
          </caption>
          <thead>
            <tr class="border-b">
              <th class="p-2">Loss year</th>
              <th class="p-2">Opening / new loss</th>
              <th class="p-2">Used</th>
              <th class="p-2">Remaining next year</th>
              <th class="p-2">Expiring unused</th>
              <th class="p-2">Last usable income year</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="balance in calculation.carryforwards"
              :key="balance.origin_income_year"
              class="border-b last:border-0"
            >
              <th class="p-2 font-normal">
                {{ balance.origin_income_year }}{{ balance.generated > 0 ? ' (new)' : '' }}
              </th>
              <td class="p-2">{{ formatCurrency(balance.opening + balance.generated) }}</td>
              <td class="p-2">{{ formatCurrency(balance.consumed) }}</td>
              <td class="p-2">{{ formatCurrency(balance.remaining) }}</td>
              <td class="p-2">{{ formatCurrency(balance.expiring) }}</td>
              <td class="p-2">{{ balance.final_income_year }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </CardContent>
  </Card>
</template>
