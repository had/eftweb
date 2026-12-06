import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { setImmediate } from 'node:timers/promises'
import test from 'node:test'
import * as Vue from 'vue'
import { taxReturnFieldGroups } from '../src/lib/taxReturnFields.js'

const donationTypes = [
  {
    code: 'public_interest',
    label: 'Public interest',
    periods: [{ value: 'annual', tax_return_box: '7UF' }],
  },
  {
    code: 'election_campaign',
    label: 'Election campaign',
    periods: [{ value: 'annual', tax_return_box: '7UF' }],
  },
  {
    code: 'people_in_need',
    label: 'People in need',
    periods: [
      { value: 'before_change', tax_return_box: '7UD' },
      { value: 'from_change', tax_return_box: '7UQ' },
    ],
  },
]
const fields = (result) =>
  Object.fromEntries(
    result.groups.flatMap((group) => group.fields.map((field) => [field.code, field.amount])),
  )

test('aggregates income per taxpayer and donations per box before rounding', () => {
  const result = taxReturnFieldGroups({
    income: [
      { taxpayer_role: 'taxpayer1', known_employment_income: '100.25' },
      { taxpayer_role: 'taxpayer1', known_employment_income: '100.25' },
      { taxpayer_role: 'taxpayer2', known_employment_income: '999.49' },
    ],
    donationTypes,
    donations: [
      { donation_type: 'public_interest', payment_period: 'annual', amount: '100.25' },
      { donation_type: 'election_campaign', payment_period: 'annual', amount: '22.25' },
      { donation_type: 'people_in_need', payment_period: 'before_change', amount: '1000' },
      { donation_type: 'people_in_need', payment_period: 'from_change', amount: '1500' },
    ],
  })
  assert.deepEqual(fields(result), { '1AJ': 201, '1BJ': 999, '7UF': 123, '7UD': 1000, '7UQ': 1500 })
  assert.deepEqual(
    result.groups.map((group) => group.title),
    ['Employment income', 'Donations'],
  )
  assert.equal(result.groups[1].fields[0].label, 'Public interest · Election campaign')
})

test('includes all saved IFU fields, including fields outside tax estimation', () => {
  const result = taxReturnFieldGroups({
    ifu: [
      { box_2dc: '110.30', box_2tr: '20' },
      { box_2dc: '12.20', box_2tr: null },
    ],
    ifuGroups: [
      {
        title: 'Interests and dividends',
        fields: [
          { key: 'box_2dc', code: '2DC', label: 'Dividends' },
          { key: 'box_2tr', code: '2TR', label: 'Interest' },
          { key: 'box_2tt', code: '2TT', label: 'Participatory loans' },
        ],
      },
    ],
  })
  assert.deepEqual(fields(result), { '2DC': 123, '2TR': 20 })
})

test('uses the saved stock aggregate with net loss and edited acquisition fields', () => {
  const result = taxReturnFieldGroups({
    stocks: { '3VG': 0, '3VH': '200', '1TZ': '123', '1UZ': '20', '1WZ': 0, '1TT': '50', '1UT': 0 },
  })
  assert.deepEqual(fields(result), { '3VH': 200, '1TZ': 123, '1UZ': 20, '1TT': 50 })
})

test('empty inputs and amounts rounding to zero produce no fields', () => {
  assert.deepEqual(taxReturnFieldGroups().groups, [])
  assert.deepEqual(taxReturnFieldGroups({ stocks: { '3VG': '0.49' } }).groups, [])
})

test('annual 3VZ is included independently of statement groups and rounds for declaration', () => {
  assert.deepEqual(fields(taxReturnFieldGroups({ annual: { box_3vz: '10000.50' } })), { '3VZ': 10001 })
  assert.deepEqual(taxReturnFieldGroups({ annual: { box_3vz: null } }).groups, [])
})

test('annual 4BA is included independently and keeps the separate 3VZ amount', () => {
  const result = taxReturnFieldGroups({ annual: { box_3vz: '2000.25', box_4ba: '10000.50' } })
  assert.deepEqual(fields(result), { '3VZ': 2000, '4BA': 10001 })
  assert.deepEqual(result.groups.map((group) => group.title), ['Property gains', 'Rental profit'])
  assert.deepEqual(taxReturnFieldGroups({ annual: { box_4ba: null } }).groups, [])
})

test('does not invent unpublished donation codes or silently drop unknown rules', () => {
  const donations = [{ donation_type: 'public_interest', amount: '123' }]
  const result = taxReturnFieldGroups({
    donations,
    donationTypes: [
      {
        code: 'public_interest',
        label: 'Public interest',
        periods: [{ value: 'annual', tax_return_box: null }],
      },
    ],
  })
  assert.deepEqual(result.groups, [])
  assert.deepEqual(result.pendingDonations, ['Public interest'])
  assert.throws(() => taxReturnFieldGroups({ donations }), /filing-year rules/)
})

function mountDrawer(t, get) {
  const source = readFileSync(
    new URL('../src/components/tax-return-detail/TaxReturnFieldsDrawer.vue', import.meta.url),
    'utf8',
  )
  const script = source
    .match(/<script setup>([\s\S]*?)<\/script>/)[1]
    .replace(/^import[\s\S]*?from ['"][^'"]+['"];?\s*$/gm, '')
  const props = Vue.reactive({ taxReturn: { id: 1, year: 2026, has_income_statements: true } })
  let unmount
  const scope = Vue.effectScope()
  const setup = new Function(
    'defineProps',
    'onBeforeUnmount',
    'ref',
    'watch',
    'axios',
    'taxReturnFieldGroups',
    `${script}\nreturn { open, loading, error, groups, loadFields }`,
  )
  const view = scope.run(() =>
    setup(
      () => props,
      (fn) => {
        unmount = fn
      },
      Vue.ref,
      Vue.watch,
      { get },
      taxReturnFieldGroups,
    ),
  )
  t.after(() => {
    unmount()
    scope.stop()
  })
  return { view, props }
}
const flush = async () => {
  await Vue.nextTick()
  await setImmediate()
}

test('loads enabled groups on opening and refreshes saved totals on reopening', async (t) => {
  const requests = []
  const { view } = mountDrawer(t, async (url) => {
    requests.push(url)
    if (url.endsWith('/annual-amounts')) return { data: {} }
    return {
      data: [{ taxpayer_role: 'taxpayer1', known_employment_income: requests.filter((path) => path.endsWith('/income-statements')).length * 100 }],
    }
  })
  assert.equal(requests.length, 0)
  view.open.value = true
  await flush()
  assert.deepEqual(requests, ['/api/tax-returns/1/income-statements', '/api/tax-returns/1/annual-amounts'])
  assert.equal(view.groups.value[0].fields[0].amount, 100)
  view.open.value = false
  await flush()
  view.open.value = true
  await flush()
  assert.equal(view.groups.value[0].fields[0].amount, 200)
})

test('a late response cannot replace fields for the newly selected return', async (t) => {
  let resolveOld
  const { view, props } = mountDrawer(t, (url) => url.endsWith('/annual-amounts') ? Promise.resolve({ data: {} }) :
    url.includes('/1/')
      ? new Promise((resolve) => {
          resolveOld = resolve
        })
      : Promise.resolve({ data: [{ taxpayer_role: 'taxpayer1', known_employment_income: '222' }] }),
  )
  view.open.value = true
  await flush()
  props.taxReturn = { ...props.taxReturn, id: 2 }
  await flush()
  resolveOld({ data: [{ taxpayer_role: 'taxpayer1', known_employment_income: '111' }] })
  await flush()
  assert.equal(view.groups.value[0].fields[0].amount, 222)
  assert.equal(view.loading.value, false)
})

test('drawer loads annual amounts with every statement group off and refreshes on reopen', async (t) => {
  let amount = '10000'
  const requests = []
  const { view, props } = mountDrawer(t, async (url) => {
    requests.push(url)
    return { data: { box_3vz: amount } }
  })
  props.taxReturn = { id: 1, year: 2026 }
  view.open.value = true
  await flush()
  assert.deepEqual(requests, ['/api/tax-returns/1/annual-amounts'])
  assert.equal(view.groups.value[0].fields[0].code, '3VZ')
  assert.equal(view.groups.value[0].fields[0].amount, 10000)
  view.open.value = false
  await flush()
  amount = '20000'
  view.open.value = true
  await flush()
  assert.equal(view.groups.value[0].fields[0].amount, 20000)
})

test('failed loads clear previous values and allow retry', async (t) => {
  let fail = true
  const { view } = mountDrawer(t, async () => {
    if (fail) throw new Error('Offline')
    return { data: [{ taxpayer_role: 'taxpayer1', known_employment_income: '123' }] }
  })
  view.open.value = true
  await flush()
  assert.match(view.error.value, /Could not load/)
  assert.deepEqual(view.groups.value, [])
  fail = false
  await view.loadFields()
  assert.equal(view.error.value, '')
  assert.equal(view.groups.value[0].fields[0].amount, 123)
})
