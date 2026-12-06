<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import axios from 'axios'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

const props = defineProps({
  taxReturnId: { type: Number, required: true },
  filingYear: { type: Number, required: true },
})
const emit = defineEmits(['changed', 'cancel'])
const amount = ref('')
const savedAmount = ref(null)
const loading = ref(false)
const loaded = ref(false)
const error = ref('')
const message = ref('')
let generation = 0
onBeforeUnmount(() => {
  generation += 1
})

const load = async () => {
  const current = ++generation
  amount.value = ''
  savedAmount.value = null
  loaded.value = false
  loading.value = true
  error.value = ''
  message.value = ''
  try {
    const { data } = await axios.get(`/api/tax-returns/${props.taxReturnId}/annual-amounts`)
    if (current !== generation) return
    amount.value = data.box_3vz ?? ''
    savedAmount.value = data.box_3vz
    loaded.value = true
  } catch (requestError) {
    if (current === generation)
      error.value = requestError.response?.data?.error || 'Could not load property gains.'
  } finally {
    if (current === generation) loading.value = false
  }
}
watch(() => [props.taxReturnId, props.filingYear], load, { immediate: true })

const persist = async (value) => {
  if (loading.value || !loaded.value) return
  const current = generation
  loading.value = true
  error.value = ''
  message.value = ''
  try {
    const { data } = await axios.put(`/api/tax-returns/${props.taxReturnId}/annual-amounts`, {
      box_3vz: value,
    })
    if (current !== generation) return
    amount.value = data.box_3vz ?? ''
    savedAmount.value = data.box_3vz
    message.value = 'Property gains saved.'
    emit('changed', data)
  } catch (requestError) {
    if (current === generation)
      error.value = requestError.response?.data?.error || 'Could not save property gains.'
  } finally {
    if (current === generation) loading.value = false
  }
}
const save = () => persist(amount.value === '' ? null : amount.value)
const remove = () => persist(null)
</script>

<template>
  <section
    id="property-gains-fields"
    class="mt-6 space-y-4 border-t pt-6"
    :aria-busy="loading"
    aria-labelledby="property-gains-title"
  >
    <div class="space-y-1">
      <h3 id="property-gains-title" class="font-semibold">Property gains</h3>
      <p class="text-sm text-muted-foreground">
        Filing year {{ filingYear }} · income earned in {{ filingYear - 1 }}
      </p>
    </div>
    <form class="space-y-4" @submit.prevent="save">
      <div class="max-w-xl space-y-2">
        <Label for="annual-3vz">3VZ · Already-taxed property gains (EUR)</Label>
        <Input
          id="annual-3vz"
          v-model="amount"
          type="number"
          min="0"
          step="0.01"
          :disabled="loading || !loaded"
          aria-describedby="annual-3vz-help"
        />
        <p id="annual-3vz-help" class="text-sm text-muted-foreground">
          Enter the annual taxable gain reported in box 3VZ, already taxed when the property was
          sold. It increases reference fiscal income (RFR) without another income-tax or
          social-contribution charge. Leave blank to clear it.
        </p>
      </div>
      <p v-if="error" role="alert" class="text-sm text-destructive">{{ error }}</p>
      <p v-if="message" role="status" class="text-sm text-muted-foreground">{{ message }}</p>
      <Button type="submit" :disabled="loading || !loaded">{{
        loading && loaded ? 'Saving…' : 'Save property gains'
      }}</Button>
      <Button
        v-if="savedAmount === null"
        type="button"
        variant="outline"
        class="ml-2"
        :disabled="loading"
        @click="$emit('cancel')"
        >Cancel</Button
      >
      <Button
        v-if="loaded && savedAmount !== null"
        type="button"
        variant="outline"
        class="ml-2"
        :disabled="loading"
        @click="remove"
        >Remove property gains</Button
      >
      <Button v-if="!loaded && !loading" type="button" variant="outline" class="ml-2" @click="load"
        >Retry loading</Button
      >
    </form>
  </section>
</template>
