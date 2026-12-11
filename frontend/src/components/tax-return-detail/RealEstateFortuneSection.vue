<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import axios from 'axios'
import { Trash2 } from 'lucide-vue-next'
import { TooltipProvider } from 'reka-ui'
import EditableText from '@/components/EditableText.vue'
import FormFieldRow from '@/components/FormFieldRow.vue'
import InfoTooltip from '@/components/InfoTooltip.vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { formatCurrency, formatPercent } from '@/lib/numberFormat.js'
import {
  applyIfiTransfer,
  cloneIfiDeclaration,
  emptyIfiDeclaration,
  ifiRowId,
  ifiTransferCandidates,
} from '@/lib/realEstateFortune.js'

const props = defineProps({
  taxReturnId: { type: Number, required: true },
  familyId: { type: Number, required: true },
  filingYear: { type: Number, required: true },
  estimate: { type: Object, default: null },
  estimationLoading: Boolean,
  estimationError: { type: String, default: '' },
})
const emit = defineEmits(['changed', 'count'])
const draft = ref(emptyIfiDeclaration())
const saved = ref(emptyIfiDeclaration())
const loaded = ref(false)
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const message = ref('')
const candidates = ref(null)
const transferring = ref(false)
const newAssetId = ref(null)
let generation = 0
onBeforeUnmount(() => {
  generation += 1
})
const dirty = computed(() => JSON.stringify(draft.value) !== JSON.stringify(saved.value))
const result = computed(() => props.estimate?.real_estate_fortune)
const url = () => `/api/tax-returns/${props.taxReturnId}/real-estate-fortune`

const load = async () => {
  const request = ++generation
  loaded.value = false
  loading.value = true
  saving.value = false
  transferring.value = false
  error.value = ''
  message.value = ''
  candidates.value = null
  newAssetId.value = null
  draft.value = emptyIfiDeclaration()
  saved.value = emptyIfiDeclaration()
  try {
    const response = await axios.get(url())
    if (request !== generation) return
    saved.value = cloneIfiDeclaration(response.data)
    draft.value = cloneIfiDeclaration(response.data)
    loaded.value = true
    emit('count', response.data.assets.length)
  } catch (requestError) {
    if (request === generation)
      error.value =
        requestError.response?.data?.error || 'Could not load IFI declaration. Please retry.'
  } finally {
    if (request === generation) loading.value = false
  }
}
watch(() => [props.taxReturnId, props.familyId], load, { immediate: true })

const save = async () => {
  if (!loaded.value || saving.value || candidates.value) return
  saving.value = true
  error.value = ''
  message.value = ''
  const request = generation
  try {
    const response = await axios.put(url(), cloneIfiDeclaration(draft.value))
    if (request !== generation) return
    saved.value = cloneIfiDeclaration(response.data)
    draft.value = cloneIfiDeclaration(response.data)
    message.value = 'IFI declaration saved.'
    emit('count', response.data.assets.length)
    emit('changed')
  } catch (requestError) {
    if (request === generation)
      error.value =
        requestError.response?.data?.error ||
        'Could not save IFI declaration. Your edits are retained; please retry.'
  } finally {
    if (request === generation) saving.value = false
  }
}
const cancel = () => {
  newAssetId.value = null
  draft.value = cloneIfiDeclaration(saved.value)
  candidates.value = null
  error.value = ''
  message.value = ''
}
const previewTransfer = async () => {
  if (transferring.value || saving.value) return
  transferring.value = true
  error.value = ''
  const request = generation
  try {
    const response = await axios.get(`/api/families/${props.familyId}/properties`)
    if (request === generation)
      candidates.value = ifiTransferCandidates(response.data, draft.value.assets, props.filingYear)
  } catch (requestError) {
    if (request === generation)
      error.value =
        requestError.response?.data?.error || 'Could not load property estimates. Please retry.'
  } finally {
    if (request === generation) transferring.value = false
  }
}
const transfer = () => {
  draft.value.assets = applyIfiTransfer(draft.value.assets, candidates.value)
  draft.value.reviewed = false
  candidates.value = null
}
const addAsset = () => {
  const id = ifiRowId()
  newAssetId.value = id
  draft.value.assets.push({
    id,
    source_property_id: null,
    name: '',
    value: '',
    is_principal_home: false,
    property_kind: null,
  })
}
const choosePrincipalHome = (rows, selected, checked) => {
  if (checked) selected.property_kind = 'built'
  for (const row of rows) {
    if (row === selected) row.is_principal_home = checked
    else if (checked) row.is_principal_home = false
  }
}
const removeAsset = (asset) => {
  if (draft.value.debts.some((debt) => debt.asset_id === asset.id)) {
    error.value = 'Remove or reassign this property’s debts before removing the property.'
    return
  }
  draft.value.assets = draft.value.assets.filter((row) => row.id !== asset.id)
}
const addDebt = () =>
  draft.value.debts.push({
    id: ifiRowId(),
    asset_id: draft.value.assets[0]?.id || '',
    description: '',
    category: 'acquisition',
    outstanding_amount: '',
    eligible_amount: '',
  })
const addDonation = () =>
  draft.value.donations.push({
    id: ifiRowId(),
    recipient: '',
    recipient_location: null,
    payment_date: '',
    receipt_reference: '',
    amount: '',
  })
</script>

<template>
  <TooltipProvider :delay-duration="150">
    <section class="space-y-4" aria-label="Real estate fortune (IFI)">
      <div class="flex items-center gap-1">
        <h2 class="text-xl font-semibold">Real estate fortune (IFI)</h2>
        <InfoTooltip label="About real estate fortune (IFI)" clickable>
          <p>
            Property values and debt on January 1, {{ filingYear }}. This return also reports
            {{ filingYear - 1 }} income.
          </p>
          <p>
            Directly held taxable property only. SCI/SCPI holdings, usufruct and special exemptions
            are outside this first version.
          </p>
        </InfoTooltip>
      </div>
      <p v-if="loading" role="status">Loading IFI declaration…</p>
      <div v-if="error" role="alert" class="text-sm text-destructive">
        {{ error }}
        <Button v-if="!loaded && !loading" variant="outline" @click="load">Retry</Button>
      </div>
      <p v-if="message" role="status" class="text-sm">{{ message }}</p>
      <form v-if="loaded" class="space-y-4" @submit.prevent="save">
        <fieldset :disabled="saving || transferring" class="min-w-0 space-y-4">
          <Card>
            <CardHeader class="flex flex-row items-center gap-1">
              <CardTitle>Declared properties</CardTitle>
              <InfoTooltip label="About declared properties" clickable>
                <p>
                  Enter the household’s combined share before the principal-home allowance. A couple
                  owning 60/40 includes 100%; a half share with a sibling outside the household
                  includes 50%.
                </p>
                <p>
                  IFI household membership can differ from income-tax membership. Adult children
                  attached for income tax have their own IFI household.
                </p>
                <p>
                  Only one eligible directly owned principal home can receive the 30% allowance.
                  Selecting a new principal home clears the previous selection.
                </p>
                <p>
                  Choose the property type so the Tax return fields drawer can distinguish buildings
                  from other unbuilt property.
                </p>
              </InfoTooltip>
            </CardHeader>
            <CardContent class="space-y-4">
              <div class="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="outline"
                  :disabled="Boolean(candidates)"
                  @click="previewTransfer"
                  >{{ transferring ? 'Loading estimates…' : 'Transfer property estimates' }}</Button
                >
                <Button type="button" variant="outline" @click="addAsset">Add property</Button>
              </div>
              <fieldset v-if="candidates" class="min-w-0 space-y-3 rounded-md border p-3">
                <legend class="px-1">
                  <span class="inline-flex items-center gap-1 font-medium"
                    >Review January 1 transfer
                    <InfoTooltip label="About property transfers" clickable>
                      <p>
                        Inventory values are current estimates, without a valuation date. Correct
                        them for January 1, {{ filingYear }} and the household’s combined share.
                      </p>
                      <p>
                        Existing entries are replaced only when selected. Debts and manual entries
                        are preserved. Applying a principal home replaces the declaration’s previous
                        principal-home selection.
                      </p>
                    </InfoTooltip>
                  </span>
                </legend>
                <div
                  v-for="(row, index) in candidates"
                  :key="row.source_property_id"
                  class="space-y-3 border-b pb-3 last:border-b-0"
                >
                  <label class="flex items-center gap-2 font-medium"
                    ><input v-model="row.selected" type="checkbox" :disabled="row.disabled" />
                    {{ row.existing ? 'Replace saved values for' : 'Include' }}
                    {{ row.name }}</label
                  >
                  <p class="text-xs text-muted-foreground">
                    Acquired: {{ row.acquisition_date || 'Unknown' }} · Sold:
                    {{ row.sell_date || '—' }}. {{ row.note }}
                  </p>
                  <FormFieldRow label="Value on January 1 (€)" :for-id="`transfer-value-${index}`">
                    <Input
                      :id="`transfer-value-${index}`"
                      v-model="row.value"
                      type="number"
                      min="0"
                      max="999999999999.99"
                      step="0.01"
                      :disabled="!row.selected"
                    />
                  </FormFieldRow>
                  <FormFieldRow label="Principal home" :for-id="`transfer-principal-${index}`">
                    <input
                      :id="`transfer-principal-${index}`"
                      :checked="row.is_principal_home"
                      type="checkbox"
                      :disabled="!row.selected"
                      class="size-4 accent-primary"
                      @change="choosePrincipalHome(candidates, row, $event.target.checked)"
                    />
                  </FormFieldRow>
                </div>
                <p v-if="!candidates.length" class="text-sm">
                  No inventory properties. You can add a property manually.
                </p>
                <div class="flex flex-wrap gap-2">
                  <Button type="button" @click="transfer">Apply selected values to draft</Button
                  ><Button type="button" variant="outline" @click="candidates = null"
                    >Cancel transfer</Button
                  >
                </div>
              </fieldset>
              <div
                v-for="(asset, index) in draft.assets"
                :key="asset.id"
                class="min-w-0 space-y-3 rounded-md border p-3"
              >
                <div class="flex items-start justify-between gap-2">
                  <EditableText
                    v-model="asset.name"
                    label="Property name"
                    placeholder="Property name"
                    :autofocus="asset.id === newAssetId"
                    :disabled="saving || transferring"
                    :maxlength="256"
                    required
                    class="min-w-0 flex-1"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    class="shrink-0 text-destructive"
                    :aria-label="`Remove ${asset.name || 'property'}`"
                    @click="removeAsset(asset)"
                    ><Trash2 class="size-4" aria-hidden="true"
                  /></Button>
                </div>
                <FormFieldRow label="Value on January 1 (€)" :for-id="`ifi-value-${index}`">
                  <Input
                    :id="`ifi-value-${index}`"
                    v-model="asset.value"
                    type="number"
                    min="0"
                    max="999999999999.99"
                    step="0.01"
                    required
                  />
                </FormFieldRow>
                <FormFieldRow
                  label="Property type for filing"
                  :for-id="`ifi-property-kind-${index}`"
                >
                  <select
                    :id="`ifi-property-kind-${index}`"
                    v-model="asset.property_kind"
                    class="h-9 w-full min-w-0 rounded-md border bg-background px-3 text-sm"
                  >
                    <option :value="null">Choose property type</option>
                    <option value="built">Building / built property</option>
                    <option value="unbuilt" :disabled="asset.is_principal_home">
                      Other unbuilt property
                    </option>
                  </select>
                </FormFieldRow>
                <FormFieldRow label="Principal home" :for-id="`ifi-principal-${index}`">
                  <input
                    :id="`ifi-principal-${index}`"
                    :checked="asset.is_principal_home"
                    type="checkbox"
                    class="size-4 accent-primary"
                    @change="choosePrincipalHome(draft.assets, asset, $event.target.checked)"
                  />
                </FormFieldRow>
              </div>
              <p v-if="!draft.assets.length" class="text-sm text-muted-foreground">
                No properties declared. Saving an empty, reviewed declaration records zero assets.
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader class="flex flex-row items-center gap-1">
              <CardTitle>Real estate debt</CardTitle>
              <InfoTooltip label="About real estate debt" clickable>
                <p>
                  Enter liabilities owed by the household on January 1 for taxable property. Use
                  remaining debt, not original borrowing or annual repayments.
                </p>
                <p>
                  Adjust eligible amounts manually for in-fine/no-term loans and related-party
                  restrictions; these adjustments are not calculated automatically.
                </p>
                <p>
                  Principal-home debt is deducted in full up to that home’s taxable value. The
                  global debt limit is calculated automatically.
                </p>
              </InfoTooltip>
            </CardHeader>
            <CardContent class="space-y-4">
              <Button
                type="button"
                variant="outline"
                :disabled="!draft.assets.length"
                @click="addDebt"
                >Add debt</Button
              >
              <fieldset
                v-for="(debt, index) in draft.debts"
                :key="debt.id"
                class="min-w-0 space-y-3 rounded-md border p-3"
              >
                <legend class="px-1 text-sm font-medium">Debt {{ index + 1 }}</legend>
                <FormFieldRow label="Related property" :for-id="`ifi-debt-property-${index}`">
                  <select
                    :id="`ifi-debt-property-${index}`"
                    v-model="debt.asset_id"
                    class="h-9 w-full min-w-0 rounded-md border bg-background px-3 text-sm"
                    required
                  >
                    <option v-for="asset in draft.assets" :key="asset.id" :value="asset.id">
                      {{ asset.name || 'Unnamed property' }}
                    </option>
                  </select>
                </FormFieldRow>
                <FormFieldRow label="Description" :for-id="`ifi-debt-description-${index}`">
                  <Input
                    :id="`ifi-debt-description-${index}`"
                    v-model="debt.description"
                    maxlength="256"
                    required
                  />
                </FormFieldRow>
                <FormFieldRow label="Category" :for-id="`ifi-debt-category-${index}`">
                  <select
                    :id="`ifi-debt-category-${index}`"
                    v-model="debt.category"
                    class="h-9 w-full min-w-0 rounded-md border bg-background px-3 text-sm"
                  >
                    <option value="acquisition">Property acquisition</option>
                    <option value="works">Eligible works</option>
                    <option value="property_tax">Property taxes</option>
                    <option value="other_eligible">Other eligible liability</option>
                  </select>
                </FormFieldRow>
                <FormFieldRow
                  label="January 1 outstanding amount (€)"
                  :for-id="`ifi-debt-outstanding-${index}`"
                >
                  <Input
                    :id="`ifi-debt-outstanding-${index}`"
                    v-model="debt.outstanding_amount"
                    type="number"
                    min="0"
                    max="999999999999.99"
                    step="0.01"
                    required
                  />
                </FormFieldRow>
                <FormFieldRow
                  label="Eligible deductible amount (€)"
                  :for-id="`ifi-debt-eligible-${index}`"
                >
                  <Input
                    :id="`ifi-debt-eligible-${index}`"
                    v-model="debt.eligible_amount"
                    type="number"
                    min="0"
                    :max="debt.outstanding_amount || '999999999999.99'"
                    step="0.01"
                    required
                  />
                </FormFieldRow>
                <Button type="button" variant="outline" @click="draft.debts.splice(index, 1)"
                  >Remove debt</Button
                >
              </fieldset>
            </CardContent>
          </Card>
          <Card>
            <CardHeader class="flex flex-row items-center gap-1">
              <CardTitle>IFI donations (75% reduction)</CardTitle>
              <InfoTooltip label="About IFI donations" clickable>
                <p>
                  Only donations qualifying under article 978 are eligible. A 75% income-tax
                  donation category does not establish IFI eligibility.
                </p>
                <p>
                  Enter only the amount allocated to IFI; the same portion cannot also receive an
                  income-tax reduction. Independently entered receipts must not duplicate another
                  claim. The reduction is capped at €50,000 and the IFI due, without refund or
                  carryforward.
                </p>
                <p>
                  Payments must be after the previous filing deadline through the current applicable
                  deadline, inclusive. If deadlines are unknown or unverified, the donation estimate
                  is provisional. Record the applicable filing method, zone and source when
                  verifying the dates.
                </p>
              </InfoTooltip>
            </CardHeader>
            <CardContent class="space-y-4">
              <div class="min-w-0 space-y-3 rounded-md border p-3">
                <FormFieldRow
                  :label="`${filingYear - 1} filing deadline`"
                  for-id="ifi-previous-deadline"
                >
                  <Input
                    id="ifi-previous-deadline"
                    v-model="draft.previous_deadline"
                    type="date"
                    :min="`${filingYear - 1}-01-01`"
                    :max="`${filingYear - 1}-12-31`"
                    @update:model-value="draft.donation_window_confirmed = false"
                  />
                </FormFieldRow>
                <FormFieldRow
                  :label="`${filingYear} filing deadline`"
                  for-id="ifi-current-deadline"
                >
                  <Input
                    id="ifi-current-deadline"
                    v-model="draft.current_deadline"
                    type="date"
                    :min="`${filingYear}-01-01`"
                    :max="`${filingYear}-12-31`"
                    @update:model-value="draft.donation_window_confirmed = false"
                  />
                </FormFieldRow>
                <FormFieldRow label="Filing method / zone and source" for-id="ifi-deadline-context">
                  <Input
                    id="ifi-deadline-context"
                    v-model="draft.deadline_context"
                    maxlength="256"
                    placeholder="Online, zone 2, official filing calendar"
                  />
                </FormFieldRow>
                <FormFieldRow label="Filing deadlines verified" for-id="ifi-deadlines-verified">
                  <input
                    id="ifi-deadlines-verified"
                    v-model="draft.donation_window_confirmed"
                    type="checkbox"
                    class="size-4 accent-primary"
                  />
                </FormFieldRow>
              </div>
              <Button type="button" variant="outline" @click="addDonation">Add IFI donation</Button>
              <fieldset
                v-for="(donation, index) in draft.donations"
                :key="donation.id"
                class="min-w-0 space-y-3 rounded-md border p-3"
              >
                <legend class="px-1 text-sm font-medium">IFI donation {{ index + 1 }}</legend>
                <FormFieldRow label="Eligible recipient" :for-id="`ifi-recipient-${index}`">
                  <Input
                    :id="`ifi-recipient-${index}`"
                    v-model="donation.recipient"
                    maxlength="256"
                    required
                  />
                </FormFieldRow>
                <FormFieldRow
                  label="Recipient established in"
                  :for-id="`ifi-recipient-location-${index}`"
                >
                  <select
                    :id="`ifi-recipient-location-${index}`"
                    v-model="donation.recipient_location"
                    class="h-9 w-full min-w-0 rounded-md border bg-background px-3 text-sm"
                  >
                    <option :value="null">Choose recipient location</option>
                    <option value="france">France</option>
                    <option value="europe">Another eligible European state</option>
                  </select>
                </FormFieldRow>
                <FormFieldRow
                  label="Payment date (as on the receipt)"
                  :for-id="`ifi-payment-${index}`"
                >
                  <Input
                    :id="`ifi-payment-${index}`"
                    v-model="donation.payment_date"
                    type="date"
                    :min="`${filingYear - 1}-01-01`"
                    :max="draft.current_deadline || `${filingYear}-12-31`"
                    required
                  />
                </FormFieldRow>
                <FormFieldRow label="Receipt reference (optional)" :for-id="`ifi-receipt-${index}`">
                  <Input
                    :id="`ifi-receipt-${index}`"
                    v-model="donation.receipt_reference"
                    maxlength="256"
                  />
                </FormFieldRow>
                <FormFieldRow
                  label="Amount allocated exclusively to IFI (€)"
                  :for-id="`ifi-donation-${index}`"
                >
                  <Input
                    :id="`ifi-donation-${index}`"
                    v-model="donation.amount"
                    type="number"
                    min="0"
                    max="999999999999.99"
                    step="0.01"
                    required
                  />
                </FormFieldRow>
                <Button type="button" variant="outline" @click="draft.donations.splice(index, 1)"
                  >Remove IFI donation</Button
                >
              </fieldset>
            </CardContent>
          </Card>
          <label class="flex items-start gap-2 text-sm"
            ><input v-model="draft.reviewed" class="mt-1" type="checkbox" required /> I reviewed the
            January 1 values for the household’s combined ownership, direct ownership and allowance
            eligibility, deductible debt, and eligible donation amounts allocated exclusively to
            IFI.</label
          >
          <div class="flex flex-wrap gap-2">
            <Button type="submit" :disabled="Boolean(candidates)">{{
              saving ? 'Saving…' : 'Save IFI declaration'
            }}</Button
            ><Button type="button" variant="outline" @click="cancel">Cancel edits</Button>
          </div>
        </fieldset>
      </form>
      <Card>
        <CardHeader class="flex flex-row items-center gap-1">
          <CardTitle>IFI estimate</CardTitle>
          <InfoTooltip label="About the IFI estimate" clickable>
            <p>The estimate uses the saved declaration. Save your changes to recalculate.</p>
            <p>
              {{
                result?.liable
                  ? 'Net taxable wealth exceeds the €1.3 million liability threshold.'
                  : 'No IFI is due when net taxable wealth does not exceed €1.3 million.'
              }}
            </p>
            <ul v-if="result?.warnings?.length" class="list-disc space-y-1 pl-4">
              <li v-for="warning in result.warnings" :key="warning">{{ warning }}</li>
            </ul>
            <p v-else>Estimate before income-based IFI plafonnement and foreign IFI credits.</p>
          </InfoTooltip>
        </CardHeader>
        <CardContent class="space-y-3" aria-live="polite" :aria-busy="estimationLoading">
          <p v-if="dirty" class="text-sm text-muted-foreground">
            The estimate uses the saved declaration. Save your changes to recalculate.
          </p>
          <p v-if="estimationLoading" role="status">Calculating IFI…</p>
          <p
            v-else-if="estimationError || result?.status === 'error'"
            role="alert"
            class="text-sm text-destructive"
          >
            {{ estimationError || result.error }}
            <Button variant="outline" @click="emit('changed')">Retry estimate</Button>
          </p>
          <template v-else-if="result?.status === 'ready'">
            <p v-if="result.provisional" class="text-sm font-medium">Provisional estimate</p>
            <dl class="space-y-2">
              <div
                v-for="(label, field) in {
                  taxable_assets: 'Taxable assets after allowances',
                  outstanding_debt: 'Entered outstanding debt',
                  eligible_debt: 'Eligible debt after property limits',
                  allowed_debt: 'Allowed debt after global limit',
                  net_taxable_wealth: 'Net taxable wealth',
                  gross_ifi: 'IFI before décote',
                  decote: 'Décote',
                  ifi_before_donations: 'IFI before donations',
                  eligible_donations: 'Donations allocated to IFI',
                  donation_reduction: 'IFI donation reduction',
                  estimated_ifi: 'Estimated payable IFI',
                }"
                :key="field"
                class="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] items-baseline gap-4"
              >
                <dt class="text-sm text-muted-foreground">{{ label }}</dt>
                <dd class="font-medium tabular-nums">{{ formatCurrency(result[field]) }}</dd>
              </div>
            </dl>
            <details>
              <summary class="cursor-pointer text-sm font-medium">
                Progressive IFI calculation
              </summary>
              <div class="overflow-x-auto">
                <table class="mt-2 w-full text-left text-sm">
                  <caption class="sr-only">
                    IFI brackets for
                    {{
                      filingYear
                    }}
                  </caption>
                  <thead>
                    <tr>
                      <th class="p-2">From</th>
                      <th class="p-2">To</th>
                      <th class="p-2">Rate</th>
                      <th class="p-2">Taxable portion</th>
                      <th class="p-2">Tax</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="bracket in result.brackets" :key="bracket.lower_bound">
                      <td class="p-2">{{ formatCurrency(bracket.lower_bound) }}</td>
                      <td class="p-2">
                        {{
                          bracket.upper_bound == null
                            ? 'Above'
                            : formatCurrency(bracket.upper_bound)
                        }}
                      </td>
                      <td class="p-2">{{ formatPercent(bracket.rate) }}</td>
                      <td class="p-2">{{ formatCurrency(bracket.base) }}</td>
                      <td class="p-2">{{ formatCurrency(bracket.tax) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </details>
          </template>
          <p v-else class="text-sm text-muted-foreground">
            Save a reviewed IFI declaration to calculate the estimate.
          </p>
        </CardContent>
      </Card>
    </section>
  </TooltipProvider>
</template>
