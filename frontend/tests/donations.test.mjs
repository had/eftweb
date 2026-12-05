import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { setImmediate } from 'node:timers/promises'
import test from 'node:test'
import * as Vue from 'vue'
import { parse } from 'vue/compiler-sfc'
import {
  carryforwardPayload,
  carryforwardRows,
  carryforwardSummary,
  donationPeriod,
} from '../src/lib/donations.js'

const flush = async () => {
  await Vue.nextTick()
  await setImmediate()
}
const categories = [
  {
    code: 'people_in_need',
    filing_year: 2026,
    periods: [
      { value: 'before_change', tax_return_box: '7UD', tax_reduction: '75%' },
      { value: 'from_change', tax_return_box: '7UQ', tax_reduction: '75%' },
    ],
  },
  {
    code: 'public_interest',
    filing_year: 2026,
    periods: [{ value: 'annual', tax_return_box: '7UF', tax_reduction: '66%' }],
  },
]

function setup(t, path, props, axios, returned) {
  const { descriptor } = parse(readFileSync(new URL(path, import.meta.url), 'utf8'))
  const script = descriptor.scriptSetup.content.replace(
    /^import[\s\S]*?from ['"][^'"]+['"]\n/gm,
    '',
  )
  const scope = Vue.effectScope()
  const emitted = []
  const unmount = []
  const bindings = {
    ref: Vue.ref,
    computed: Vue.computed,
    watch: Vue.watch,
    axios,
    donationPeriod,
    carryforwardPayload,
    carryforwardRows,
    defineProps: () => props,
    defineEmits:
      () =>
      (...args) =>
        emitted.push(args),
    onBeforeUnmount: (callback) => unmount.push(callback),
  }
  const view = scope.run(() =>
    new Function(...Object.keys(bindings), `${script}\nreturn { ${returned} }`)(
      ...Object.values(bindings),
    ),
  )
  t.after(() => {
    unmount.forEach((callback) => callback())
    scope.stop()
  })
  return { view, emitted }
}

test('donation periods default earlier, preserve edits, and reset on category change', async (t) => {
  const calls = []
  const props = Vue.reactive({
    open: false,
    taxReturnId: 5,
    donationTypes: categories,
    donationStatement: null,
  })
  const { view } = setup(
    t,
    '../src/components/DonationStatementFormModal.vue',
    props,
    {
      post: async (...args) => {
        calls.push(args)
      },
      put: async (...args) => {
        calls.push(args)
      },
    },
    'name, amount, donationType, paymentPeriod, selectedPeriod, submit',
  )
  props.open = true
  await flush()
  assert.equal(view.paymentPeriod.value, 'before_change')
  view.name.value = 'Annual giving'
  view.amount.value = '2500.00'
  view.paymentPeriod.value = 'from_change'
  assert.equal(view.selectedPeriod.value.tax_return_box, '7UQ')
  await view.submit()
  assert.equal(calls[0][0], '/api/tax-returns/5/donation-statements')
  assert.equal(calls[0][1].amount, 2500) // Preferential ceilings must not block full amounts.
  assert.equal(calls[0][1].payment_period, 'from_change')
  view.donationType.value = 'public_interest'
  assert.equal(view.paymentPeriod.value, 'annual')
  props.open = false
  await flush()
  props.donationStatement = {
    id: 9,
    name: 'Later',
    amount: '500.00',
    donation_type: 'people_in_need',
    payment_period: 'from_change',
  }
  props.open = true
  await flush()
  assert.equal(view.paymentPeriod.value, 'from_change')
  await view.submit()
  assert.equal(calls[1][0], '/api/donation-statements/9')
  assert.equal(calls[1][1].payment_period, 'from_change')
})

test('carryforward years refer to payment years and blank entries are omitted', () => {
  const rows = carryforwardRows(2026, [{ origin_income_year: 2024, amount: '12.50' }])
  assert.deepEqual(
    rows.map((row) => row.origin_income_year),
    [2020, 2021, 2022, 2023, 2024],
  )
  assert.deepEqual(carryforwardPayload(rows), [{ origin_income_year: 2024, amount: '12.50' }])
  rows[0].amount = '0'
  assert.equal(carryforwardPayload(rows)[0].amount, '0')
})

test('Done saves carryforward balances, refreshes estimates, and closes after success', async (t) => {
  const calls = []
  const props = Vue.reactive({ taxReturnId: 5, filingYear: 2026, estimate: null })
  const { view, emitted } = setup(
    t,
    '../src/components/tax-return-detail/DonationCarryforwards.vue',
    props,
    {
      get: async (url) => {
        calls.push(['get', url])
        return { data: [{ origin_income_year: 2024, amount: '500.00' }] }
      },
      put: async (...args) => {
        calls.push(['put', ...args])
      },
    },
    'rows, error, save',
  )
  await flush()
  view.rows.value[0].amount = '100.00'
  await view.save()
  assert.deepEqual(calls[1], [
    'put',
    '/api/tax-returns/5/donation-carryforwards',
    [
      { origin_income_year: 2020, amount: '100.00' },
      { origin_income_year: 2024, amount: '500.00' },
    ],
  ])
  assert.deepEqual(
    emitted.filter(([event]) => event === 'changed'),
    [['changed']],
  )
  assert.deepEqual(emitted.filter(([event]) => event === 'loaded').at(-1), ['loaded', calls[1][2]])
  assert.deepEqual(emitted.at(-1), ['done'])
  assert.equal(view.error.value, '')
})

test('Done waits for the save, prevents duplicate submissions, and stays open for retry after failure', async (t) => {
  let rejectSave
  let writes = 0
  const props = Vue.reactive({ taxReturnId: 5, filingYear: 2026, estimate: null })
  const { view, emitted } = setup(
    t,
    '../src/components/tax-return-detail/DonationCarryforwards.vue',
    props,
    {
      get: async () => ({ data: [] }),
      put: async () => {
        writes += 1
        if (writes === 1)
          return new Promise((resolve, reject) => {
            rejectSave = reject
          })
      },
    },
    'rows, error, loading, save',
  )
  await flush()
  view.rows.value[0].amount = '100.00'
  const saving = view.save()
  assert.equal(view.loading.value, true)
  assert.equal(
    emitted.some(([event]) => event === 'done'),
    false,
  )
  await view.save()
  assert.equal(writes, 1)
  rejectSave({ response: { data: { error: 'Could not save balances' } } })
  await saving
  assert.equal(view.error.value, 'Could not save balances')
  assert.equal(view.rows.value[0].amount, '100.00')
  assert.equal(view.loading.value, false)
  assert.equal(
    emitted.some(([event]) => event === 'done' || event === 'changed'),
    false,
  )
  await view.save()
  assert.equal(writes, 2)
  assert.deepEqual(emitted.at(-1), ['done'])
})

test('carryforward responses from an old return cannot replace current balances', async (t) => {
  let oldResolve
  const props = Vue.reactive({ taxReturnId: 5, filingYear: 2026, estimate: null })
  const { view } = setup(
    t,
    '../src/components/tax-return-detail/DonationCarryforwards.vue',
    props,
    {
      get: (url) =>
        url.includes('/5/')
          ? new Promise((resolve) => {
              oldResolve = resolve
            })
          : Promise.resolve({ data: [{ origin_income_year: 2025, amount: '20.00' }] }),
    },
    'rows, error',
  )
  props.taxReturnId = 6
  props.filingYear = 2027
  await flush()
  oldResolve({ data: [{ origin_income_year: 2024, amount: '999.00' }] })
  await flush()
  assert.deepEqual(carryforwardPayload(view.rows.value), [
    { origin_income_year: 2025, amount: '20.00' },
  ])
})

test('a failed carryforward load cannot save blank balances over existing data', async (t) => {
  let writes = 0
  const props = Vue.reactive({ taxReturnId: 5, filingYear: 2026, estimate: null })
  const { view } = setup(
    t,
    '../src/components/tax-return-detail/DonationCarryforwards.vue',
    props,
    {
      get: async () => {
        throw new Error('Network error')
      },
      put: async () => {
        writes += 1
      },
    },
    'rows, error, save',
  )
  await flush()
  await view.save()
  assert.equal(writes, 0)
  assert.match(view.error.value, /Could not load/)
})

test('carryforward summary excludes current donations from used balances and includes new excess', () => {
  assert.equal(carryforwardSummary(2026, undefined), null)
  assert.deepEqual(
    carryforwardSummary(2026, [
      { origin_income_year: 2020, opening: 100, consumed: 0, remaining: 0, expiring: 100 },
      { origin_income_year: 2024, opening: 900, consumed: 600, remaining: 300, expiring: 0 },
      { origin_income_year: 2025, opening: 1000, consumed: 700, remaining: 300, expiring: 0 },
    ]),
    { hasOpening: true, hasCarryforwards: true, used: 600, remaining: 600, expiring: 100 },
  )
  const noCarryforwards = carryforwardSummary(2026, [
    { origin_income_year: 2025, opening: 1000, consumed: 1000, remaining: 0, expiring: 0 },
  ])
  assert.equal(noCarryforwards.hasCarryforwards, false)
  assert.equal(noCarryforwards.used, 0)
})
