import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import * as Vue from 'vue'
import * as icons from 'lucide-vue-next'
import { compileScript, parse } from 'vue/compiler-sfc'

const descriptor = parse(
  readFileSync(
    new URL('../src/components/tax-return-detail/IncomeStatementsSection.vue', import.meta.url),
    'utf8',
  ),
).descriptor
const code = compileScript(descriptor, { id: 'income-test', inlineTemplate: true })
  .content.replace(
    /^import \{([^}]+)\} from ['"]vue['"]$/gm,
    (_, names) => `const {${names.replace(/ as /g, ': ')}} = Vue`,
  )
  .replace(
    /^import \{([^}]+)\} from ['"]@\/components\/ui\/[^'"]+['"]$/gm,
    (_, names) => `const {${names}} = components`,
  )
  .replace(
    /^import \{([^}]+)\} from ['"]lucide-vue-next['"]$/gm,
    (_, names) => `const {${names}} = icons`,
  )
  .replace(/^import PropertyGainsFields from ['"].*?['"]$/gm, '')
  .replace('export default', 'return')

const container = Vue.defineComponent({
  setup:
    (_, { slots }) =>
    () =>
      Vue.h('div', slots.default?.()),
})
const components = Object.fromEntries(
  ['Card', 'CardHeader', 'CardTitle', 'CardContent'].map((name) => [name, container]),
)
components.Button = Vue.defineComponent({
  setup:
    (_, { slots }) =>
    () =>
      Vue.h('button', slots.default?.()),
})
// Test the real Income section's interactions; HTTP/form behavior is exercised
// separately against the real PropertyGainsFields component.
const fields = Vue.defineComponent({
  emits: ['changed', 'cancel'],
  setup:
    (_, { emit }) =>
    () =>
      Vue.h('section', { id: 'property-gains-fields' }, [
        Vue.h('button', { onClick: () => emit('cancel') }, 'Cancel'),
        Vue.h(
          'button',
          { onClick: () => emit('changed', { box_3vz: null }) },
          'Remove property gains',
        ),
      ]),
})
const Income = new Function('Vue', 'components', 'icons', 'PropertyGainsFields', code)(
  Vue,
  components,
  icons,
  fields,
)

function mount(t, initial = {}) {
  const props = Vue.reactive({
    taxReturnId: 1,
    filingYear: 2026,
    propertyGain: null,
    employmentEnabled: true,
    family: { taxpayer1: { first_name: 'First', last_name: 'Taxpayer' } },
    statements: [],
    ...initial,
  })
  const events = []
  // A small Vue host keeps real event dispatch and conditional mounting without
  // adding a DOM library to this repository's Node-based component tests.
  const detach = (node) => {
    if (node.parent) node.parent.children.splice(node.parent.children.indexOf(node), 1)
  }
  const renderer = Vue.createRenderer({
    createElement: (tag) => ({ tag, children: [], props: {} }),
    createText: (text) => ({ text }),
    createComment: (text) => ({ comment: text }),
    insert(node, parent, anchor) {
      detach(node)
      const position = anchor ? parent.children.indexOf(anchor) : -1
      parent.children.splice(position < 0 ? parent.children.length : position, 0, node)
      node.parent = parent
    },
    remove: detach,
    setText: (node, text) => {
      node.text = text
    },
    setElementText: (node, text) => {
      node.text = text
      node.children = []
    },
    patchProp: (node, key, _, value) => {
      node.props[key] = value
    },
    parentNode: (node) => node.parent,
    nextSibling: (node) => node.parent?.children[node.parent.children.indexOf(node) + 1],
  })
  const root = { children: [] }
  const app = renderer.createApp({
    setup: () => () =>
      Vue.h(Income, {
        ...props,
        onPropertyGainsChanged: (data) => {
          events.push(data)
          props.propertyGain = data.box_3vz
        },
      }),
  })
  app.mount(root)
  t.after(() => app.unmount())
  const nodes = (node = root) => [node, ...(node.children || []).flatMap(nodes)]
  const text = (node) => (node.text || '') + (node.children || []).map(text).join('')
  const button = (label) => nodes().find((node) => node.tag === 'button' && text(node) === label)
  const hasFields = () => nodes().some((node) => node.props?.id === 'property-gains-fields')
  return { props, events, button, hasFields }
}

test('Add property gains reveals the fields and Cancel dismisses an unsaved addition', async (t) => {
  const view = mount(t)
  assert.equal(view.hasFields(), false)
  assert.ok(view.button('Add income statement'))
  view.button('Add property gains').props.onClick()
  await Vue.nextTick()
  assert.equal(view.hasFields(), true)
  assert.equal(view.button('Add property gains'), undefined)
  view.button('Cancel').props.onClick()
  await Vue.nextTick()
  assert.equal(view.hasFields(), false)
  assert.ok(view.button('Add property gains'))
  assert.deepEqual(view.events, [])
})

test('saved gains reopen with employment disabled; removing hides them and zero remains visible', async (t) => {
  const view = mount(t, { propertyGain: '10000.00', employmentEnabled: false })
  assert.equal(view.hasFields(), true)
  assert.equal(view.button('Add income statement'), undefined)
  view.button('Remove property gains').props.onClick()
  await Vue.nextTick()
  assert.equal(view.hasFields(), false)
  assert.deepEqual(view.events, [{ box_3vz: null }])
  view.props.propertyGain = '0.00'
  await Vue.nextTick()
  assert.equal(view.hasFields(), true)
})
