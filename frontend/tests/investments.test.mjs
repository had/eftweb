import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import * as Vue from 'vue'
import { parse } from 'vue/compiler-sfc'
import { ifuAllocation } from '../src/lib/investments.js'
import { taxReturnFieldGroups } from '../src/lib/taxReturnFields.js'

const mixed = { box_2tr: '1000', box_2zz: '1000', box_2bh: '1000' }
test('allocation is needed only for ambiguous mixed income at different rates', () => {
  assert.deepEqual(ifuAllocation(2026, mixed), { lower: 0, upper: 1000, needed: true })
  assert.equal(ifuAllocation(2027, mixed).needed, true)
  assert.equal(ifuAllocation(2028, mixed).needed, true)
  assert.equal(ifuAllocation(2025, mixed).needed, false)
  assert.equal(ifuAllocation(2026, { box_2zz: '1000', box_2bh: '500' }).needed, false)
  assert.equal(ifuAllocation(2026, { ...mixed, box_2bh: '2000' }).needed, false)
  assert.equal(ifuAllocation(2026, { ...mixed, box_2cg: '10' }).needed, false)
  assert.equal(ifuAllocation(2026, { ...mixed, box_2tt: '10' }).needed, false)
})

test('the allocation helper is never presented as a declaration box', () => {
  const { groups } = taxReturnFieldGroups({
    ifu: [{ box_2ch: 3000, life_insurance_2bh_share: 500 }],
    ifuGroups: [
      {
        title: 'Life',
        fields: [
          { key: 'box_2ch', code: '2CH', label: 'Life proceeds' },
          {
            key: 'life_insurance_2bh_share',
            code: '2BH allocation',
            label: 'Helper',
            conditional: true,
          },
        ],
      },
    ],
  })
  assert.deepEqual(groups[0].fields, [{ code: '2CH', label: 'Life proceeds', amount: 3000 }])
})

function setupForm(t, request) {
  const props = Vue.reactive({
    open: false,
    taxReturnId: 7,
    filingYear: 2026,
    ifuStatement: null,
    fieldGroups: [
      {
        title: 'IFU',
        fields: ['box_2tr', 'box_2zz', 'box_2bh', 'box_2ch', 'life_insurance_2bh_share'].map(
          (key) => ({ key }),
        ),
      },
    ],
  })
  const { descriptor } = parse(
    readFileSync(new URL('../src/components/IfuStatementFormModal.vue', import.meta.url), 'utf8'),
  )
  const script = descriptor.scriptSetup.content.replace(
    /^import[\s\S]*?from ['"][^'"]+['"]\n/gm,
    '',
  )
  const scope = Vue.effectScope()
  const emitted = []
  const bindings = {
    ref: Vue.ref,
    computed: Vue.computed,
    watch: Vue.watch,
    ifuAllocation,
    axios: { put: request, post: request },
    defineProps: () => props,
    defineEmits:
      () =>
      (...args) =>
        emitted.push(args),
  }
  const view = scope.run(() =>
    new Function(
      ...Object.keys(bindings),
      `${script}\nreturn {title, amounts, allocation, showAllocation, error, submit}`,
    )(...Object.values(bindings)),
  )
  t.after(() => scope.stop())
  return { props, view, emitted }
}

test('editing preserves explicit zero and closing/reopening restores saved allocation', async (t) => {
  const calls = []
  const { props, view, emitted } = setupForm(t, async (...args) => calls.push(args))
  props.ifuStatement = { id: 8, title: 'Mixed bank', ...mixed, life_insurance_2bh_share: '0.00' }
  props.open = true
  await Vue.nextTick()
  assert.equal(view.showAllocation.value, true)
  assert.equal(view.amounts.value.life_insurance_2bh_share, '0.00')
  await view.submit()
  assert.equal(calls[0][0], '/api/ifu-statements/8')
  assert.equal(calls[0][1].life_insurance_2bh_share, 0)
  assert.deepEqual(emitted.at(-1), ['update:open', false])
  props.open = false
  await Vue.nextTick()
  view.amounts.value.life_insurance_2bh_share = '123'
  props.open = true
  await Vue.nextTick()
  assert.equal(view.amounts.value.life_insurance_2bh_share, '0.00')
})

test('missing allocation stays saveable and failed saves preserve all form values', async (t) => {
  const { props, view, emitted } = setupForm(t, async () => {
    throw { response: { data: { error: 'Could not save' } } }
  })
  props.open = true
  await Vue.nextTick()
  view.title.value = 'Bank'
  Object.assign(view.amounts.value, mixed, { box_2ch: '3000' })
  assert.equal(view.allocation.value.needed, true)
  await view.submit()
  assert.equal(view.error.value, 'Could not save')
  assert.equal(view.amounts.value.box_2ch, '3000')
  assert.equal(view.amounts.value.life_insurance_2bh_share, '')
  assert.deepEqual(emitted, [])
})
