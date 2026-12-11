<script setup>
import { ref, watch } from 'vue'
import axios from 'axios'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

const props = defineProps({
  open: Boolean,
  familyId: Number,
  taxReturn: Object,
})

const emit = defineEmits(['update:open', 'saved'])

const year = ref(new Date().getFullYear())
const configuration = ref({
  has_income_statements: false,
  has_donation_statements: false,
  has_investment_statements: false,
  has_stock_statements: false,
  has_real_estate_fortune: false,
})
const error = ref('')
const loading = ref(false)

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      year.value = props.taxReturn?.year ?? new Date().getFullYear()
      configuration.value = {
        has_income_statements: props.taxReturn?.has_income_statements ?? false,
        has_donation_statements: props.taxReturn?.has_donation_statements ?? false,
        has_investment_statements: props.taxReturn?.has_investment_statements ?? false,
        has_stock_statements: props.taxReturn?.has_stock_statements ?? false,
        has_real_estate_fortune: props.taxReturn?.has_real_estate_fortune ?? false,
      }
      error.value = ''
    }
  },
)

const close = () => {
  if (!loading.value) {
    emit('update:open', false)
    error.value = ''
  }
}

const submit = async () => {
  error.value = ''
  if (!Number.isInteger(year.value)) {
    error.value = 'Enter a valid tax-return year.'
    return
  }

  loading.value = true
  try {
    if (props.taxReturn) {
      await axios.put(`/api/tax-returns/${props.taxReturn.id}`, configuration.value)
    } else {
      await axios.post(`/api/families/${props.familyId}/tax-returns`, {
        year: year.value,
        ...configuration.value,
      })
    }
    emit('saved')
    emit('update:open', false)
  } catch (requestError) {
    error.value =
      requestError.response?.data?.error || 'Failed to add the tax return. Please try again.'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <Dialog :open="open" @update:open="close">
    <DialogContent class="sm:max-w-[425px]">
      <DialogHeader>
        <DialogTitle>{{ taxReturn ? 'Edit Tax Return' : 'Add a New Tax Return' }}</DialogTitle>
      </DialogHeader>

      <form class="space-y-4 py-4" @submit.prevent="submit">
        <div class="space-y-2">
          <Label for="tax-return-year">Filing year *</Label>
          <Input
            id="tax-return-year"
            v-model.number="year"
            type="number"
            :disabled="Boolean(taxReturn)"
            required
          />
        </div>
        <p class="text-sm text-muted-foreground">
          Covers income and income-tax donations paid in {{ Number(year) - 1 }}. IFI uses property
          values and debt on January 1, {{ year }} and its own donation period.
        </p>
        <div class="space-y-3">
          <p class="font-medium">Information groups</p>
          <label class="flex items-center gap-2"
            ><input v-model="configuration.has_income_statements" type="checkbox" /> Income
            statements (employment, property gains and rental profit)</label
          >
          <label class="flex items-center gap-2"
            ><input v-model="configuration.has_donation_statements" type="checkbox" /> Donation
            statements</label
          >
          <label class="flex items-center gap-2"
            ><input v-model="configuration.has_investment_statements" type="checkbox" /> Investment
            statements (GFI forests and life insurance)</label
          >
          <label class="flex items-center gap-2"
            ><input v-model="configuration.has_stock_statements" type="checkbox" /> Stock
            gains/losses</label
          >
          <label class="flex items-center gap-2"
            ><input v-model="configuration.has_real_estate_fortune" type="checkbox" /> Real estate
            fortune (IFI)</label
          >
        </div>
        <p v-if="error" class="text-sm text-destructive">{{ error }}</p>
      </form>

      <DialogFooter>
        <Button type="button" variant="outline" :disabled="loading" @click="close">Cancel</Button>
        <Button :disabled="loading" @click="submit">
          {{ loading ? 'Saving...' : taxReturn ? 'Save Changes' : 'Add Tax Return' }}
        </Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
