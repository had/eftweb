import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { setImmediate } from 'node:timers/promises'
import test from 'node:test'
import * as Vue from 'vue'
import { compileScript, parse } from 'vue/compiler-sfc'
import { renderToString } from 'vue/server-renderer'
import { ANNUAL_INCOME_FIELDS } from '../src/lib/annualIncomeFields.js'

const descriptor = parse(
  readFileSync(
    new URL('../src/components/tax-return-detail/AnnualIncomeFields.vue', import.meta.url),
    'utf8',
  ),
).descriptor
const flush = async () => {
  await Vue.nextTick()
  await setImmediate()
}

function setup(t, axios, fieldKey = 'box_3vz') {
  const script = descriptor.scriptSetup.content.replace(
    /^import[\s\S]*?from ['"][^'"]+['"]\n/gm,
    '',
  )
  const props = Vue.reactive({ taxReturnId: 1, filingYear: 2026, fieldKey })
  const emitted = [],
    unmount = []
  const scope = Vue.effectScope()
  const bindings = {
    ref: Vue.ref,
    computed: Vue.computed,
    watch: Vue.watch,
    ANNUAL_INCOME_FIELDS,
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
      `${script}\nreturn { amount, savedAmount, loading, loaded, error, message, load, save, remove }`,
    )(...Object.values(bindings)),
  )
  t.after(() => {
    unmount.forEach((fn) => fn())
    scope.stop()
  })
  return { view, props, emitted }
}

test('loads, edits, saves once, refreshes the estimate after success and reloads saved amounts', async (t) => {
  let saved = '100.00',
    resolveSave
  const requests = []
  const { view, emitted } = setup(t, {
    get: async () => ({ data: { box_3vz: saved } }),
    put: async (url, body) => {
      requests.push({ url, body })
      return new Promise((resolve) => {
        resolveSave = resolve
      })
    },
  })
  await flush()
  assert.equal(view.amount.value, '100.00')
  view.amount.value = '10000.25'
  const saving = view.save()
  await view.save()
  assert.equal(requests.length, 1)
  assert.deepEqual(requests[0], {
    url: '/api/tax-returns/1/annual-amounts',
    body: { box_3vz: '10000.25' },
  })
  assert.deepEqual(emitted, [])
  saved = '10000.25'
  resolveSave({ data: { box_3vz: saved } })
  await saving
  assert.deepEqual(emitted, [['changed', { box_3vz: saved }]])
  assert.match(view.message.value, /saved/)
  await view.load()
  assert.equal(view.amount.value, saved)
})

test('empty input clears the annual amount, while an explicit zero is preserved', async (t) => {
  const bodies = []
  const { view } = setup(t, {
    get: async () => ({ data: { box_3vz: '100.00' } }),
    put: async (_, body) => {
      bodies.push(body)
      return { data: body }
    },
  })
  await flush()
  view.amount.value = ''
  await view.save()
  assert.equal(view.amount.value, '')
  view.amount.value = 0
  await view.save()
  assert.deepEqual(bodies, [{ box_3vz: null }, { box_3vz: 0 }])
})

test('failed save preserves the user draft and allows retry without reporting a change', async (t) => {
  let fail = true
  const { view, emitted } = setup(t, {
    get: async () => ({ data: { box_3vz: null } }),
    put: async (_, body) => {
      if (fail) throw { response: { data: { error: 'Could not save' } } }
      return { data: body }
    },
  })
  await flush()
  view.amount.value = '123.45'
  await view.save()
  assert.equal(view.amount.value, '123.45')
  assert.match(view.error.value, /Could not save/)
  assert.deepEqual(emitted, [])
  fail = false
  await view.save()
  assert.equal(view.error.value, '')
  assert.deepEqual(emitted, [['changed', { box_3vz: '123.45' }]])
})

test('failed load clears stale values and prevents blank overwrites until a successful retry', async (t) => {
  let fail = false,
    writes = 0
  const { view } = setup(t, {
    get: async () => {
      if (fail) throw new Error('Offline')
      return { data: { box_3vz: '123.45' } }
    },
    put: async () => {
      writes += 1
    },
  })
  await flush()
  fail = true
  await view.load()
  await view.save()
  assert.equal(view.amount.value, '')
  assert.equal(view.loaded.value, false)
  assert.equal(writes, 0)
  assert.match(view.error.value, /Could not load/)
  fail = false
  await view.load()
  assert.equal(view.amount.value, '123.45')
  assert.equal(view.loaded.value, true)
})

test('late load and save responses cannot replace a different return or refresh its estimate', async (t) => {
  let resolveLoad, resolveSave
  const { view, props, emitted } = setup(t, {
    get: (url) =>
      url.includes('/1/')
        ? new Promise((resolve) => {
            resolveLoad = resolve
          })
        : Promise.resolve({ data: { box_3vz: '200.00' } }),
    put: () =>
      new Promise((resolve) => {
        resolveSave = resolve
      }),
  })
  await flush()
  props.taxReturnId = 2
  await flush()
  resolveLoad({ data: { box_3vz: '100.00' } })
  await flush()
  assert.equal(view.amount.value, '200.00')
  view.amount.value = '300'
  const saving = view.save()
  props.taxReturnId = 3
  await flush()
  resolveSave({ data: { box_3vz: '300.00' } })
  await saving
  assert.equal(view.amount.value, '200.00')
  assert.deepEqual(emitted, [])
})

test('removing saved property gains clears 3VZ and tells the income section to hide the form', async (t) => {
  const { view, emitted } = setup(t, {
    get: async () => ({ data: { box_3vz: '100.00' } }),
    put: async (_, body) => {
      assert.deepEqual(body, { box_3vz: null })
      return { data: body }
    },
  })
  await flush()
  assert.equal(view.savedAmount.value, '100.00')
  await view.remove()
  assert.equal(view.savedAmount.value, null)
  assert.deepEqual(emitted, [['changed', { box_3vz: null }]])
})

test('a failed removal leaves the saved gain and editor available', async (t) => {
  const { view, emitted } = setup(t, {
    get: async () => ({ data: { box_3vz: '100.00' } }),
    put: async () => {
      throw new Error('Offline')
    },
  })
  await flush()
  await view.remove()
  assert.equal(view.amount.value, '100.00')
  assert.equal(view.savedAmount.value, '100.00')
  assert.deepEqual(emitted, [])
})

test('rental profit saves only 4BA, preserves 3VZ, reloads and clears independently', async (t) => {
  let saved = { box_3vz: '2000.25', box_4ba: null }
  const { view, emitted } = setup(
    t,
    {
      get: async () => ({ data: { ...saved } }),
      put: async (_, body) => {
        assert.deepEqual(Object.keys(body), ['box_4ba'])
        saved = { ...saved, ...body }
        return { data: { ...saved } }
      },
    },
    'box_4ba',
  )
  await flush()
  view.amount.value = '10000.25'
  await view.save()
  assert.equal(saved.box_3vz, '2000.25')
  assert.deepEqual(emitted, [['changed', { box_4ba: '10000.25' }]])
  assert.match(view.message.value, /Rental profit saved/)
  await view.load()
  assert.equal(view.amount.value, '10000.25')
  await view.remove()
  assert.deepEqual(saved, { box_3vz: '2000.25', box_4ba: null })
  assert.deepEqual(emitted.at(-1), ['changed', { box_4ba: null }])
})

test('a late response for a different annual field cannot overwrite its draft', async (t) => {
  let resolveFirst
  const { view, props } = setup(t, {
    get: () =>
      !resolveFirst
        ? new Promise((resolve) => {
            resolveFirst = resolve
          })
        : Promise.resolve({ data: { box_4ba: '200.00' } }),
  })
  await flush()
  props.fieldKey = 'box_4ba'
  await flush()
  resolveFirst({ data: { box_3vz: '100.00' } })
  await flush()
  assert.equal(view.amount.value, '200.00')
})

test('annual fields explain the income year and distinguish 3VZ gains from 4BA net rent', async () => {
  const compiled = compileScript(descriptor, { id: 'annual-test', inlineTemplate: true }).content
  const code = compiled
    .replace(
      /^import \{([^}]+)\} from ['"]vue['"]$/gm,
      (_, names) => `const {${names.replace(/ as /g, ': ')}} = Vue`,
    )
    .replace(
      /^import \{([^}]+)\} from ['"]@\/components\/ui\/[^'"]+['"]$/gm,
      (_, names) => `const {${names}} = components`,
    )
    .replace(/^import axios from ['"]axios['"]$/gm, '')
    .replace(/^import \{ ANNUAL_INCOME_FIELDS \} from ['"].*?['"]$/gm, '')
    .replace('export default', 'return')
  const stub = Vue.defineComponent({
    setup:
      (_, { slots }) =>
      () =>
        Vue.h('div', slots.default?.()),
  })
  const components = Object.fromEntries(
    ['Card', 'CardHeader', 'CardTitle', 'CardContent', 'Input', 'Label', 'Button'].map((name) => [
      name,
      stub,
    ]),
  )
  const component = new Function('Vue', 'components', 'axios', 'ANNUAL_INCOME_FIELDS', code)(
    Vue,
    components,
    {
      get: async () => ({ data: { box_3vz: null } }),
    },
    ANNUAL_INCOME_FIELDS,
  )
  const html = await renderToString(
    Vue.createSSRApp(component, { taxReturnId: 1, filingYear: 2026, fieldKey: 'box_3vz' }),
  )
  assert.match(html, /Property gains/)
  assert.doesNotMatch(html, /Annual amounts/)
  assert.match(html, /income earned in 2025/)
  assert.match(html, /3VZ · Already-taxed property gains/)
  assert.match(html, /increases reference fiscal income/)
  assert.match(html, /without another income-tax or social-contribution charge/)
  const rentalHtml = await renderToString(
    Vue.createSSRApp(component, { taxReturnId: 1, filingYear: 2026, fieldKey: 'box_4ba' }),
  )
  assert.match(rentalHtml, /Rental profit/)
  assert.match(rentalHtml, /4BA · Net taxable unfurnished rental profit/)
  assert.match(rentalHtml, /income earned in 2025/)
  assert.match(rentalHtml, /after deductible expenses/)
  assert.match(rentalHtml, /not gross rent or a property value/)
  assert.doesNotMatch(rentalHtml, /3VZ|Already-taxed property gains/)
})
