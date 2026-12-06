<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import axios from 'axios'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ANNUAL_INCOME_FIELDS } from '@/lib/annualIncomeFields.js'

const props = defineProps({
  taxReturnId: { type: Number, required: true },
  filingYear: { type: Number, required: true },
  fieldKey: { type: String, required: true, validator: (key) => key in ANNUAL_INCOME_FIELDS },
})
const field = computed(() => ANNUAL_INCOME_FIELDS[props.fieldKey])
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
    amount.value = data[props.fieldKey] ?? ''
    savedAmount.value = data[props.fieldKey]
    loaded.value = true
  } catch (requestError) {
    if (current === generation)
      error.value =
        requestError.response?.data?.error || `Could not load ${field.value.title.toLowerCase()}.`
  } finally {
    if (current === generation) loading.value = false
  }
}
watch(() => [props.taxReturnId, props.filingYear, props.fieldKey], load, { immediate: true })

const persist = async (value) => {
  if (loading.value || !loaded.value) return
  const current = generation
  loading.value = true
  error.value = ''
  message.value = ''
  try {
    const { data } = await axios.put(`/api/tax-returns/${props.taxReturnId}/annual-amounts`, {
      [props.fieldKey]: value,
    })
    if (current !== generation) return
    amount.value = data[props.fieldKey] ?? ''
    savedAmount.value = data[props.fieldKey]
    message.value = `${field.value.title} saved.`
    emit('changed', { [props.fieldKey]: data[props.fieldKey] })
  } catch (requestError) {
    if (current === generation)
      error.value =
        requestError.response?.data?.error || `Could not save ${field.value.title.toLowerCase()}.`
  } finally {
    if (current === generation) loading.value = false
  }
}
const save = () => persist(amount.value === '' ? null : amount.value)
const remove = () => persist(null)
</script>

<template>
  <section
    :id="`${field.id}-fields`"
    class="mt-6 space-y-4 border-t pt-6"
    :aria-busy="loading"
    :aria-labelledby="`${field.id}-title`"
  >
    <div class="space-y-1">
      <h3 :id="`${field.id}-title`" class="font-semibold">{{ field.title }}</h3>
      <p class="text-sm text-muted-foreground">
        Filing year {{ filingYear }} · income earned in {{ filingYear - 1 }}
      </p>
    </div>
    <form class="space-y-4" @submit.prevent="save">
      <div class="max-w-xl space-y-2">
        <Label :for="`annual-${field.code}`">{{ field.code }} · {{ field.label }} (EUR)</Label>
        <Input
          :id="`annual-${field.code}`"
          v-model="amount"
          type="number"
          min="0"
          step="0.01"
          :disabled="loading || !loaded"
          :aria-describedby="`annual-${field.code}-help`"
        />
        <p :id="`annual-${field.code}-help`" class="text-sm text-muted-foreground">
          {{ field.help }}
        </p>
      </div>
      <p v-if="error" role="alert" class="text-sm text-destructive">{{ error }}</p>
      <p v-if="message" role="status" class="text-sm text-muted-foreground">{{ message }}</p>
      <Button type="submit" :disabled="loading || !loaded">{{
        loading && loaded ? 'Saving…' : `Save ${field.title.toLowerCase()}`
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
        >Remove {{ field.title.toLowerCase() }}</Button
      >
      <Button v-if="!loaded && !loading" type="button" variant="outline" class="ml-2" @click="load"
        >Retry loading</Button
      >
    </form>
  </section>
</template>
