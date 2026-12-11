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
  assert.deepEqual(fields(taxReturnFieldGroups({ annual: { box_3vz: '10000.50' } })), {
    '3VZ': 10001,
  })
  assert.deepEqual(taxReturnFieldGroups({ annual: { box_3vz: null } }).groups, [])
})

test('annual 4BA is included independently and keeps the separate 3VZ amount', () => {
  const result = taxReturnFieldGroups({ annual: { box_3vz: '2000.25', box_4ba: '10000.50' } })
  assert.deepEqual(fields(result), { '3VZ': 2000, '4BA': 10001 })
  assert.deepEqual(
    result.groups.map((group) => group.title),
    ['Property gains', 'Rental profit'],
  )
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

test('IFI boxes use authoritative saved filing totals and checkbox instructions', () => {
  const result = taxReturnFieldGroups({
    annual: { box_4ba: '10000' },
    realEstateFortune: {
      status: 'ready',
      declaration_fields: {
        fields: [
          { code: '0IF', checked: true, label: 'Attach IFI' },
          { code: '9AA', amount: '1400000.00', label: 'Principal home after allowance' },
          { code: '9GF', amount: '95000.00', label: 'Works debt after limits' },
          { code: '9NC', amount: '1000.00', label: 'Donation payments' },
        ],
        notes: ['Complete annexes 2 and 4.'],
        source_url:
          'https://www.impots.gouv.fr/formulaire/2042-ifi/declaration-dimpot-sur-la-fortune-immobiliere',
      },
    },
  })
  const ifi = result.groups.at(-1)
  assert.equal(ifi.title, 'Real estate fortune · 2042-IFI')
  assert.equal(ifi.fields[0].checked, true)
  assert.equal(ifi.fields[1].amount, '1400000.00')
  assert.equal(ifi.fields[3].amount, '1000.00') // payments, not a 750 reduction
  assert.deepEqual(result.ifiNotes, ['Complete annexes 2 and 4.'])
  assert.equal(result.groups[0].title, 'Rental profit')
})

test('IFI pending and calculation errors are explained without hiding income fields', () => {
  for (const realEstateFortune of [
    { status: 'unprepared' },
    { status: 'error', error: 'Invalid IFI' },
    {
      status: 'ready',
      declaration_fields: { fields: [], notes: ['2027 labels await publication.'] },
    },
  ]) {
    const result = taxReturnFieldGroups({ annual: { box_4ba: '1000' }, realEstateFortune })
    assert.deepEqual(fields(result), { '4BA': 1000 })
    assert.ok(result.ifiNotes.length)
  }
  assert.deepEqual(taxReturnFieldGroups({ realEstateFortune: { status: 'disabled' } }).ifiNotes, [])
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
    `${script}\nreturn { open, loading, error, groups, loadFields, ifiNotes, ifiSourceUrl }`,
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
      data: [
        {
          taxpayer_role: 'taxpayer1',
          known_employment_income:
            requests.filter((path) => path.endsWith('/income-statements')).length * 100,
        },
      ],
    }
  })
  assert.equal(requests.length, 0)
  view.open.value = true
  await flush()
  assert.deepEqual(requests, [
    '/api/tax-returns/1/income-statements',
    '/api/tax-returns/1/annual-amounts',
  ])
  assert.equal(view.groups.value[0].fields[0].amount, 100)
  view.open.value = false
  await flush()
  view.open.value = true
  await flush()
  assert.equal(view.groups.value[0].fields[0].amount, 200)
})

test('a late response cannot replace fields for the newly selected return', async (t) => {
  let resolveOld
  const { view, props } = mountDrawer(t, (url) =>
    url.endsWith('/annual-amounts')
      ? Promise.resolve({ data: {} })
      : url.includes('/1/')
        ? new Promise((resolve) => {
            resolveOld = resolve
          })
        : Promise.resolve({
            data: [{ taxpayer_role: 'taxpayer1', known_employment_income: '222' }],
          }),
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

test('IFI-only drawer loads the shared estimate on each open and excludes disabled IFI', async (t) => {
  let amount = '1350000.00'
  const calls = []
  const { view, props } = mountDrawer(t, async (url) => {
    calls.push(url)
    if (url.endsWith('/annual-amounts')) return { data: {} }
    return {
      data: {
        income_tax: { status: 'error', error: 'Income unavailable' },
        real_estate_fortune: {
          status: 'ready',
          declaration_fields: {
            fields: [{ code: '9AB', label: 'Other buildings', amount }],
            notes: [],
          },
        },
      },
    }
  })
  props.taxReturn = { id: 1, year: 2026, has_real_estate_fortune: true }
  view.open.value = true
  await flush()
  assert.deepEqual(calls, ['/api/tax-returns/1/annual-amounts', '/api/tax-returns/1/estimation'])
  assert.equal(view.groups.value[0].fields[0].amount, amount)
  view.open.value = false
  await flush()
  amount = '2000000.00'
  view.open.value = true
  await flush()
  assert.equal(view.groups.value[0].fields[0].amount, amount)
  props.taxReturn = { ...props.taxReturn, has_real_estate_fortune: false }
  await flush()
  assert.deepEqual(view.groups.value, [])
  assert.equal(calls.filter((url) => url.endsWith('/estimation')).length, 2)
})

test('failed IFI retrieval preserves other fields and can be retried', async (t) => {
  let fail = true
  const { view, props } = mountDrawer(t, async (url) => {
    if (url.endsWith('/annual-amounts')) return { data: { box_4ba: '1000' } }
    if (fail) throw new Error('Offline')
    return { data: { real_estate_fortune: { status: 'unprepared' } } }
  })
  props.taxReturn = { id: 1, year: 2026, has_real_estate_fortune: true }
  view.open.value = true
  await flush()
  assert.equal(view.groups.value[0].fields[0].code, '4BA')
  assert.match(view.ifiNotes.value[0], /Could not load IFI/)
  assert.equal(view.error.value, '')
  fail = false
  await view.loadFields()
  assert.match(view.ifiNotes.value[0], /Save a reviewed/)
})

test('a late IFI response cannot replace the next return', async (t) => {
  let resolveOld
  const { view, props } = mountDrawer(t, (url) => {
    if (url.endsWith('/annual-amounts')) return Promise.resolve({ data: {} })
    if (url.includes('/1/'))
      return new Promise((resolve) => {
        resolveOld = resolve
      })
    return Promise.resolve({ data: { real_estate_fortune: { status: 'unprepared' } } })
  })
  props.taxReturn = { id: 1, year: 2026, has_real_estate_fortune: true }
  view.open.value = true
  await flush()
  props.taxReturn = { ...props.taxReturn, id: 2 }
  await flush()
  resolveOld({
    data: {
      real_estate_fortune: {
        status: 'ready',
        declaration_fields: {
          fields: [{ code: '9AB', amount: '9999999', label: 'Old amount' }],
          notes: [],
        },
      },
    },
  })
  await flush()
  assert.deepEqual(view.groups.value, [])
  assert.match(view.ifiNotes.value[0], /Save a reviewed/)
  assert.equal(view.loading.value, false)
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
