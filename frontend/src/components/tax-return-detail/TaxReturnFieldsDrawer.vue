<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import axios from 'axios'
import { ClipboardList, X } from 'lucide-vue-next'
import {
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogOverlay,
  DialogPortal,
  DialogRoot,
  DialogTitle,
  DialogTrigger,
} from 'reka-ui'
import { Button } from '@/components/ui/button'
import { taxReturnFieldGroups } from '@/lib/taxReturnFields.js'
import { formatNumber } from '@/lib/numberFormat.js'

const props = defineProps({ taxReturn: { type: Object, required: true } })
const open = ref(false)
const loading = ref(false)
const error = ref('')
const groups = ref([])
const pendingDonations = ref([])
const ifiNotes = ref([])
const ifiSourceUrl = ref(null)
const formatAmount = (value) =>
  formatNumber(value, { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 })
let generation = 0
onBeforeUnmount(() => {
  generation += 1
})

const loadFields = async () => {
  const current = ++generation
  if (!open.value) {
    loading.value = false
    return
  }
  groups.value = []
  pendingDonations.value = []
  ifiNotes.value = []
  ifiSourceUrl.value = null
  error.value = ''
  loading.value = true
  const taxReturn = props.taxReturn
  const base = `/api/tax-returns/${taxReturn.id}`
  const get = async (enabled, path, empty = []) => (enabled ? (await axios.get(path)).data : empty)
  try {
    const [income, donations, donationTypes, ifu, ifuGroups, stocks, annual, ifi] =
      await Promise.all([
        get(taxReturn.has_income_statements, `${base}/income-statements`),
        get(taxReturn.has_donation_statements, `${base}/donation-statements`),
        get(taxReturn.has_donation_statements, `/api/donation-types?filing_year=${taxReturn.year}`),
        get(taxReturn.has_investment_statements, `${base}/ifu-statements`),
        get(taxReturn.has_investment_statements, '/api/ifu-fields'),
        get(taxReturn.has_stock_statements, `${base}/capital-gain-statements`, {}),
        get(true, `${base}/annual-amounts`),
        get(taxReturn.has_real_estate_fortune, `${base}/estimation`, {}).catch((requestError) => ({
          real_estate_fortune: {
            status: 'error',
            error:
              requestError.response?.data?.error ||
              'Could not load IFI filing fields. Please retry.',
          },
        })),
      ])
    if (current !== generation) return
    const result = taxReturnFieldGroups({
      income,
      donations,
      donationTypes,
      ifu,
      ifuGroups,
      stocks: stocks.aggregate,
      annual,
      realEstateFortune: ifi.real_estate_fortune,
    })
    groups.value = result.groups
    pendingDonations.value = result.pendingDonations
    ifiNotes.value = result.ifiNotes
    ifiSourceUrl.value = result.ifiSourceUrl
  } catch (requestError) {
    if (current === generation)
      error.value =
        requestError.response?.data?.error || 'Could not load tax return fields. Please try again.'
  } finally {
    if (current === generation) loading.value = false
  }
}

watch([open, () => props.taxReturn], loadFields)
</script>

<template>
  <DialogRoot v-model:open="open">
    <DialogTrigger as-child>
      <Button variant="outline" size="sm" @click.stop>
        <ClipboardList class="mr-2 size-4" />Tax return fields
      </Button>
    </DialogTrigger>
    <DialogPortal>
      <DialogOverlay
        class="fixed inset-0 z-50 bg-black/50 data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=open]:fade-in-0 data-[state=closed]:fade-out-0"
      />
      <DialogContent
        class="fixed inset-y-0 right-0 z-50 flex w-full flex-col border-l bg-background shadow-xl duration-200 data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=open]:slide-in-from-right data-[state=closed]:slide-out-to-right sm:max-w-md"
      >
        <div class="border-b p-6 pr-14">
          <DialogTitle class="text-xl font-semibold"
            >Tax return fields · {{ taxReturn.year }}</DialogTitle
          >
          <DialogDescription class="mt-2 text-sm text-muted-foreground">
            Fields to enter from your saved statements and IFI declaration, grouped by category and
            rounded to whole euros per box.
          </DialogDescription>
          <DialogClose as-child>
            <Button
              variant="ghost"
              size="icon"
              class="absolute right-3 top-3"
              aria-label="Close tax return fields"
            >
              <X class="size-4" />
            </Button>
          </DialogClose>
        </div>
        <div class="min-h-0 flex-1 space-y-6 overflow-y-auto p-6" :aria-busy="loading">
          <p v-if="loading" role="status" class="text-sm text-muted-foreground">
            Loading tax return fields…
          </p>
          <div v-else-if="error" class="space-y-3">
            <p role="alert" class="text-sm text-destructive">{{ error }}</p>
            <Button variant="outline" size="sm" @click="loadFields">Try again</Button>
          </div>
          <template v-else>
            <p v-if="pendingDonations.length" role="status" class="rounded-lg bg-muted p-3 text-sm">
              Donation box labels for {{ taxReturn.year }} await publication:
              {{ pendingDonations.join(', ') }}.
            </p>
            <p
              v-if="!groups.length && !pendingDonations.length && !ifiNotes.length"
              class="text-sm text-muted-foreground"
            >
              No fields to enter yet. Add statements to this tax return to see their totals here.
            </p>
            <section v-for="group in groups" :key="group.title" class="space-y-3">
              <h2 class="text-sm font-semibold">{{ group.title }}</h2>
              <dl class="divide-y rounded-lg border px-4">
                <div v-for="field in group.fields" :key="field.code" class="py-3">
                  <div class="flex items-baseline justify-between gap-4">
                    <dt class="font-mono font-semibold">{{ field.code }}:</dt>
                    <dd class="whitespace-nowrap font-semibold tabular-nums">
                      {{ field.checked ? 'Tick this box' : formatAmount(field.amount) }}
                    </dd>
                  </div>
                  <p class="mt-1 text-xs text-muted-foreground">{{ field.label }}</p>
                </div>
              </dl>
            </section>
            <section
              v-if="ifiNotes.length"
              class="space-y-2 text-sm"
              aria-label="IFI filing guidance"
            >
              <h2 class="font-semibold">IFI filing guidance</h2>
              <ul class="list-disc space-y-2 pl-4 text-muted-foreground">
                <li v-for="note in ifiNotes" :key="note">{{ note }}</li>
              </ul>
              <a
                v-if="ifiSourceUrl"
                :href="ifiSourceUrl"
                target="_blank"
                rel="noopener noreferrer"
                class="underline underline-offset-2"
                >Official 2042-IFI form · {{ taxReturn.year }}</a
              >
              <Button variant="outline" size="sm" @click="loadFields">Refresh fields</Button>
            </section>
            <p v-if="groups.length" class="text-xs text-muted-foreground">
              Only non-zero amounts and applicable checkboxes from enabled groups are shown. Review
              prefilled amounts and any donation carryforwards when completing your return.
            </p>
          </template>
        </div>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
