import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { setImmediate } from 'node:timers/promises'
import test from 'node:test'
import * as Vue from 'vue'
import { compileScript, parse } from 'vue/compiler-sfc'
import { renderToString } from 'vue/server-renderer'
import * as numberFormat from '../src/lib/numberFormat.js'
import * as capitalHelpers from '../src/lib/capitalLosses.js'
import { capitalLossRows, capitalLossPayload } from '../src/lib/capitalLosses.js'

const flush = async () => {
  await Vue.nextTick()
  await setImmediate()
}

test('loss rows use ten original income years and preserve explicit zero', () => {
  const rows = capitalLossRows(2026, [
    { origin_income_year: 2015, amount: '0.00' },
    { origin_income_year: 2024, amount: '300.00' },
  ])
  assert.equal(rows.length, 10)
  assert.equal(rows[0].origin_income_year, 2015)
  assert.equal(rows.at(-1).origin_income_year, 2024)
  assert.deepEqual(capitalLossPayload(rows), [
    { origin_income_year: 2015, amount: '0.00' },
    { origin_income_year: 2024, amount: '300.00' },
  ])
})

function setup(t, axios) {
  const { descriptor } = parse(
    readFileSync(
      new URL('../src/components/tax-return-detail/StockLossCarryforwards.vue', import.meta.url),
      'utf8',
    ),
  )
  const script = descriptor.scriptSetup.content.replace(
    /^import[\s\S]*?from ['"][^'"]+['"]\n/gm,
    '',
  )
  const props = Vue.reactive({ taxReturnId: 1, filingYear: 2026 })
  const emitted = [],
    unmount = []
  const scope = Vue.effectScope()
  const bindings = {
    ref: Vue.ref,
    watch: Vue.watch,
    capitalLossRows,
    capitalLossPayload,
    axios,
    defineProps: () => props,
    defineEmits:
      () =>
      (...args) =>
        emitted.push(args),
    onBeforeUnmount: (fn) => unmount.push(fn),
  }
  const view = scope.run(() =>
    new Function(
      ...Object.keys(bindings),
      `${script}\nreturn { rows, loaded, loading, error, load, save }`,
    )(...Object.values(bindings)),
  )
  t.after(() => {
    unmount.forEach((fn) => fn())
    scope.stop()
  })
  return { view, props, emitted }
}

test('Done saves once, waits for success, then refreshes and closes', async (t) => {
  let resolveSave
  const calls = []
  const { view, emitted } = setup(t, {
    get: async () => ({ data: [] }),
    put: async (url, body) => {
      calls.push({ url, body })
      return new Promise((resolve) => {
        resolveSave = resolve
      })
    },
  })
  await flush()
  view.rows.value.at(-1).amount = '300'
  const save = view.save()
  await view.save()
  assert.equal(calls.length, 1)
  assert.equal(view.loading.value, true)
  assert.equal(
    emitted.some(([event]) => event === 'done'),
    false,
  )
  assert.equal(calls[0].url, '/api/tax-returns/1/capital-loss-carryforwards')
  resolveSave({ data: [{ origin_income_year: 2024, amount: '300.00' }] })
  await save
  assert.deepEqual(
    emitted.slice(-3).map(([event]) => event),
    ['loaded', 'changed', 'done'],
  )
  assert.equal(view.rows.value.at(-1).amount, '300.00')
})

test('failed save keeps edited balances and leaves the editor open for retry', async (t) => {
  const { view, emitted } = setup(t, {
    get: async () => ({ data: [] }),
    put: async () => {
      throw { response: { data: { error: 'Could not save' } } }
    },
  })
  await flush()
  view.rows.value.at(-1).amount = '900'
  await view.save()
  assert.equal(view.error.value, 'Could not save')
  assert.equal(view.rows.value.at(-1).amount, '900')
  assert.equal(
    emitted.some(([event]) => event === 'done' || event === 'changed'),
    false,
  )
})

test('a failed load cannot replace existing balances with blanks', async (t) => {
  let writes = 0
  const { view } = setup(t, {
    get: async () => {
      throw Error('offline')
    },
    put: async () => {
      writes++
    },
  })
  await flush()
  await view.save()
  assert.equal(view.loaded.value, false)
  assert.equal(writes, 0)
})

test('a previous return response cannot replace current balances', async (t) => {
  let previous
  const { view, props } = setup(t, {
    get: async (url) =>
      url.includes('/1/')
        ? new Promise((resolve) => {
            previous = resolve
          })
        : { data: [{ origin_income_year: 2024, amount: '200' }] },
  })
  props.taxReturnId = 2
  await flush()
  previous({ data: [{ origin_income_year: 2024, amount: '999' }] })
  await flush()
  assert.equal(view.rows.value.at(-1).amount, '200')
})

test('a late save cannot close the editor or alter balances for another return', async (t) => {
  let saved
  const { view, props, emitted } = setup(t, {
    get: async () => ({ data: [] }),
    put: async () =>
      new Promise((resolve) => {
        saved = resolve
      }),
  })
  await flush()
  const request = view.save()
  props.taxReturnId = 2
  await flush()
  saved({ data: [{ origin_income_year: 2024, amount: '999' }] })
  await request
  assert.equal(
    emitted.some(([event]) => event === 'done' || event === 'changed'),
    false,
  )
  assert.equal(view.rows.value.at(-1).amount, '')
})

test('the editor renders expiry and newly generated closing balances with income-year labels', async () => {
  const descriptor = parse(
    readFileSync(
      new URL('../src/components/tax-return-detail/StockLossCarryforwards.vue', import.meta.url),
      'utf8',
    ),
  ).descriptor
  const compiled = compileScript(descriptor, { id: 'loss-editor', inlineTemplate: true }).content
  const code = compiled
    .replace(
      /^import \{([^}]+)\} from ['"]vue['"]$/gm,
      (_, names) => `const {${names.replace(/ as /g, ': ')}} = Vue`,
    )
    .replace(
      /^import \{([^}]+)\} from ['"]@\/lib\/numberFormat.js['"]$/gm,
      (_, names) => `const {${names}} = numberFormat`,
    )
    .replace(
      /^import \{([^}]+)\} from ['"]@\/lib\/capitalLosses.js['"]$/gm,
      (_, names) => `const {${names}} = capitalHelpers`,
    )
    .replace(
      /^import \{([^}]+)\} from ['"]@\/components\/ui\/[^'"]+['"]$/gm,
      (_, names) => `const {${names}} = components`,
    )
    .replace(/^import axios from ['"]axios['"]$/gm, '')
    .replace('export default', 'return')
  const stub = Vue.defineComponent({
    setup:
      (_, { slots }) =>
      () =>
        Vue.h('div', slots.default?.()),
  })
  const components = Object.fromEntries(
    ['Card', 'CardHeader', 'CardTitle', 'CardContent', 'Button', 'Input', 'Label'].map((name) => [
      name,
      stub,
    ]),
  )
  const component = new Function(
    'Vue',
    'components',
    'numberFormat',
    'capitalHelpers',
    'axios',
    code,
  )(Vue, components, numberFormat, capitalHelpers, { get: async () => ({ data: [] }) })
  const html = await renderToString(
    Vue.createSSRApp(component, {
      taxReturnId: 1,
      filingYear: 2026,
      calculation: {
        carryforwards: [
          {
            origin_income_year: 2015,
            final_income_year: 2025,
            opening: 1000,
            generated: 0,
            consumed: 700,
            remaining: 0,
            expiring: 300,
          },
          {
            origin_income_year: 2025,
            final_income_year: 2035,
            opening: 0,
            generated: 400,
            consumed: 0,
            remaining: 400,
            expiring: 0,
          },
        ],
      },
    }),
  )
  assert.match(html, /Done/)
  assert.match(html, /Loss from 2015/)
  assert.match(html, /Loss from 2024/)
  assert.match(html, /Last usable income year/)
  assert.match(html, /Expiring unused/)
  assert.match(html, /2025 \(new\)/)
  assert.match(html, /2035/)
  assert.match(html, /€300\.00/)
  assert.match(html, /€400\.00/)
})
