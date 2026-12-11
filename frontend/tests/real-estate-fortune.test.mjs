import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { setImmediate } from 'node:timers/promises'
import test from 'node:test'
import * as Vue from 'vue'
import * as reka from 'reka-ui'
import * as icons from 'lucide-vue-next'
import { compileScript, parse } from 'vue/compiler-sfc'
import { renderToString } from 'vue/server-renderer'
import * as helpers from '../src/lib/realEstateFortune.js'
import * as numbers from '../src/lib/numberFormat.js'

const descriptor = parse(
  readFileSync(
    new URL('../src/components/tax-return-detail/RealEstateFortuneSection.vue', import.meta.url),
    'utf8',
  ),
).descriptor
const flush = async () => {
  await Vue.nextTick()
  await setImmediate()
}
function deferred() {
  let resolve, reject
  const promise = new Promise((ok, fail) => {
    resolve = ok
    reject = fail
  })
  return { promise, resolve, reject }
}
function setup(t, axios) {
  const props = Vue.reactive({ taxReturnId: 1, familyId: 10, filingYear: 2026 })
  const emitted = [],
    unmount = []
  const scope = Vue.effectScope()
  const bindings = {
    computed: Vue.computed,
    ref: Vue.ref,
    watch: Vue.watch,
    ...helpers,
    axios,
    defineProps: () => props,
    defineEmits:
      () =>
      (...args) =>
        emitted.push(args),
    onBeforeUnmount: (fn) => unmount.push(fn),
  }
  const script = descriptor.scriptSetup.content.replace(
    /^import[\s\S]*?from ['"][^'"]+['"]\n/gm,
    '',
  )
  const view = scope.run(() =>
    new Function(
      ...Object.keys(bindings),
      `${script}\nreturn { draft, saved, loaded, loading, saving, error, message, candidates, dirty, load, save, cancel, previewTransfer, transfer, addAsset, removeAsset, addDebt, addDonation, choosePrincipalHome, newAssetId }`,
    )(...Object.values(bindings)),
  )
  t.after(() => {
    unmount.forEach((fn) => fn())
    scope.stop()
  })
  return { view, props, emitted }
}
const property = (id, changes = {}) => ({
  id,
  name: `Property ${id}`,
  estimated_value: '1000000.00',
  acquisition_date: '2020-01-01',
  sell_date: null,
  is_principal_home: false,
  ...changes,
})
const savedDeclaration = () => ({
  ...helpers.emptyIfiDeclaration(),
  reviewed: true,
  assets: [
    {
      id: 'existing',
      name: 'Saved home',
      value: '800000.00',
      source_property_id: 1,
      is_principal_home: false,
    },
  ],
})

test('transfer filters by January 1 ownership and requires explicit selection for unknown/boundary dates and replacements', () => {
  const candidates = helpers.ifiTransferCandidates(
    [
      property(1),
      property(2),
      property(3, { acquisition_date: null }),
      property(4, { acquisition_date: '2026-01-01' }),
      property(5, { acquisition_date: '2026-01-02' }),
      property(6, { sell_date: '2025-12-31' }),
      property(7, { sell_date: '2026-01-02' }),
      property(8, { sell_date: '2026-01-01' }),
    ],
    savedDeclaration().assets,
    2026,
  )
  assert.deepEqual(
    candidates.map((row) => row.selected),
    [false, true, false, false, false, false, true, false],
  )
  assert.deepEqual(
    candidates.map((row) => row.disabled),
    [false, false, false, false, true, true, false, false],
  )
  const assets = [
    ...savedDeclaration().assets,
    { id: 'manual', name: 'Inherited half share', value: '500000.00', source_property_id: null },
  ]
  let sequence = 0
  const result = helpers.applyIfiTransfer(assets, candidates, () => `new-${++sequence}`)
  assert.equal(result[0].value, '800000.00')
  assert.equal(result[1].value, '500000.00')
  candidates[0].selected = true
  candidates[0].value = '900000.00'
  const replaced = helpers.applyIfiTransfer(result, candidates, () => `new-${++sequence}`)
  assert.equal(replaced[0].id, 'existing')
  assert.equal(replaced[0].value, '900000.00')
  assert.equal(replaced.length, result.length)
  assert.equal(assets[0].value, '800000.00')
})

test('preview cancellation makes no changes, transfer preserves debts, and property removal requires reassignment', async (t) => {
  const declaration = savedDeclaration()
  declaration.debts = [{ id: 'loan', asset_id: 'existing' }]
  const { view } = setup(t, {
    get: async (url) => ({
      data: url.endsWith('/properties') ? [property(1), property(2)] : declaration,
    }),
  })
  await flush()
  await view.previewTransfer()
  assert.equal(view.draft.value.assets.length, 1)
  view.candidates.value = null
  assert.deepEqual(view.draft.value, declaration)
  await view.previewTransfer()
  view.transfer()
  assert.equal(view.draft.value.assets.length, 2)
  assert.deepEqual(view.draft.value.debts, declaration.debts)
  assert.equal(view.draft.value.reviewed, false)
  view.removeAsset(view.draft.value.assets[0])
  assert.match(view.error.value, /debts/)
  assert.equal(view.draft.value.assets.length, 2)
  view.cancel()
  assert.deepEqual(view.draft.value, declaration)
})

test('principal-home selections are exclusive in the draft and transfer preview', async (t) => {
  const { view } = setup(t, { get: async () => ({ data: savedDeclaration() }) })
  await flush()
  view.addAsset()
  const [first, second] = view.draft.value.assets
  assert.equal(view.newAssetId.value, second.id)
  view.choosePrincipalHome(view.draft.value.assets, first, true)
  view.choosePrincipalHome(view.draft.value.assets, second, true)
  assert.deepEqual(
    view.draft.value.assets.map((row) => row.is_principal_home),
    [false, true],
  )
  view.choosePrincipalHome(view.draft.value.assets, second, false)
  assert.ok(view.draft.value.assets.every((row) => !row.is_principal_home))
  view.candidates.value = helpers.ifiTransferCandidates(
    [property(2, { is_principal_home: true }), property(3)],
    view.draft.value.assets,
    2026,
  )
  view.choosePrincipalHome(view.candidates.value, view.candidates.value[1], true)
  assert.deepEqual(
    view.candidates.value.map((row) => row.is_principal_home),
    [false, true],
  )
  view.choosePrincipalHome(view.draft.value.assets, first, true)
  view.transfer()
  assert.equal(view.draft.value.assets.filter((row) => row.is_principal_home).length, 1)
  assert.equal(view.draft.value.assets.find((row) => row.is_principal_home).source_property_id, 3)
})

test('save waits for success, prevents duplicate submissions, preserves edits on failure and refreshes the shared estimate', async (t) => {
  const pending = deferred()
  const requests = []
  let reject = true
  const { view, emitted } = setup(t, {
    get: async () => ({ data: savedDeclaration() }),
    put: async (url, body) => {
      requests.push([url, body])
      if (reject) throw new Error('Offline')
      return pending.promise
    },
  })
  await flush()
  view.draft.value.assets[0].value = '1350000.00'
  await view.save()
  assert.match(view.error.value, /retained/)
  assert.equal(view.draft.value.assets[0].value, '1350000.00')
  assert.equal(view.saved.value.assets[0].value, '800000.00')
  assert.equal(emitted.filter(([event]) => event === 'changed').length, 0)
  reject = false
  const save = view.save()
  await view.save()
  assert.equal(requests.length, 2)
  assert.equal(view.saving.value, true)
  pending.resolve({ data: requests[1][1] })
  await save
  assert.equal(requests[1][0], '/api/tax-returns/1/real-estate-fortune')
  assert.equal(view.saved.value.assets[0].value, '1350000.00')
  assert.deepEqual(emitted.at(-1), ['changed'])
  assert.equal(view.dirty.value, false)
})

test('a failed load blocks saving and a late save/transfer/load cannot change another return', async (t) => {
  let failed = true
  const save = deferred(),
    transfer = deferred(),
    oldLoad = deferred()
  const { view, props, emitted } = setup(t, {
    get: async (url) => {
      if (failed) throw new Error('Offline')
      if (url.endsWith('/properties')) return transfer.promise
      if (url.includes('/2/')) return oldLoad.promise
      return { data: savedDeclaration() }
    },
    put: () => save.promise,
  })
  await flush()
  assert.equal(view.loaded.value, false)
  await view.save()
  assert.match(view.error.value, /load/)
  failed = false
  await view.load()
  const saving = view.save(),
    transferring = view.previewTransfer()
  props.taxReturnId = 2
  await flush()
  props.taxReturnId = 3
  await flush()
  save.resolve({ data: { ...savedDeclaration(), assets: [] } })
  transfer.resolve({ data: [property(99)] })
  oldLoad.resolve({ data: helpers.emptyIfiDeclaration() })
  await Promise.all([saving, transferring])
  await flush()
  assert.equal(view.draft.value.assets[0].name, 'Saved home')
  assert.equal(view.candidates.value, null)
  assert.equal(emitted.filter(([event]) => event === 'changed').length, 0)
})

const container = Vue.defineComponent({
  setup:
    (_, { slots }) =>
    () =>
      Vue.h('div', slots.default?.()),
})
const components = Object.fromEntries(
  ['Card', 'CardHeader', 'CardTitle', 'CardContent', 'Button', 'Input'].map((name) => [
    name,
    container,
  ]),
)
components.TooltipProvider = reka.TooltipProvider
components.Trash2 = icons.Trash2
// Compile the actual tooltip so explanatory text stays absent while it is closed.
const tooltipDescriptor = parse(
  readFileSync(new URL('../src/components/InfoTooltip.vue', import.meta.url), 'utf8'),
).descriptor
const tooltipCode = compileScript(tooltipDescriptor, { id: 'ifi-tooltip', inlineTemplate: true })
  .content.replace(
    /^import \{([^}]+)\} from ['"]vue['"]$/gm,
    (_, names) => `const {${names.replace(/ as /g, ': ')}} = Vue`,
  )
  .replace(
    /^import \{([^}]+)\} from ['"]lucide-vue-next['"]$/gm,
    (_, names) => `const {${names}} = icons`,
  )
  .replace(/^import \{([^}]+)\} from ['"]reka-ui['"]$/gm, (_, names) => `const {${names}} = reka`)
  .replace('export default', 'return')
components.InfoTooltip = new Function('Vue', 'icons', 'reka', tooltipCode)(Vue, icons, reka)
components.EditableText = container
components.FormFieldRow = container
const compiled = compileScript(descriptor, { id: 'ifi-test', inlineTemplate: true })
  .content.replace(
    /^import \{([^}]+)\} from ['"]vue['"]$/gm,
    (_, names) => `const {${names.replace(/ as /g, ': ')}} = Vue`,
  )
  .replace(/^import[\s\S]*?from ['"]([^'"]+)['"];?\n/gm, (_, path) => {
    if (path === 'axios')
      return 'const axios = { get: async () => ({ data: helpers.emptyIfiDeclaration() }) }\n'
    if (path.includes('/ui/')) return ''
    return ''
  })
  .replace('export default', 'return')
const Section = new Function(
  'Vue',
  'helpers',
  ...Object.keys(components),
  ...Object.keys(helpers),
  ...Object.keys(numbers),
  compiled,
)(Vue, helpers, ...Object.values(components), ...Object.values(helpers), ...Object.values(numbers))

test('rendered IFI estimates show limitations and preserve IFI when income tax fails', async () => {
  const html = await renderToString(
    Vue.createSSRApp(Section, {
      taxReturnId: 1,
      familyId: 10,
      filingYear: 2026,
      estimate: {
        income_tax: { status: 'error', error: 'Invalid income' },
        real_estate_fortune: {
          status: 'ready',
          provisional: true,
          estimated_ifi: '1475.00',
          liable: true,
          brackets: [
            {
              lower_bound: '800000',
              upper_bound: '1300000',
              rate: 0.005,
              base: '500000',
              tax: '2500',
            },
          ],
          warnings: ['Estimate before income-based IFI plafonnement and foreign IFI credits.'],
        },
      },
    }),
  )
  assert.match(html, /€1,475\.00/)
  assert.match(html, /Provisional estimate/)
  assert.match(html, /About the IFI estimate/)
  assert.doesNotMatch(html, /plafonnement/)
  assert.match(html, /IFI brackets for 2026/)
  const failed = await renderToString(
    Vue.createSSRApp(Section, {
      taxReturnId: 1,
      familyId: 10,
      filingYear: 2026,
      estimate: { real_estate_fortune: { status: 'error', error: 'Invalid IFI' } },
    }),
  )
  assert.match(failed, /Invalid IFI/)
  assert.doesNotMatch(failed, /€0\.00/)
})
