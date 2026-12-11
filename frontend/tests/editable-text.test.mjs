import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import * as Vue from 'vue'
import { parse } from 'vue/compiler-sfc'

const descriptor = parse(
  readFileSync(new URL('../src/components/EditableText.vue', import.meta.url), 'utf8'),
).descriptor
function setup(t, changes = {}) {
  const props = Vue.reactive({
    modelValue: 'Home',
    label: 'Property name',
    required: true,
    disabled: false,
    autofocus: false,
    ...changes,
  })
  const mounted = [],
    emitted = [],
    focus = []
  const scope = Vue.effectScope()
  const bindings = {
    ref: Vue.ref,
    watch: Vue.watch,
    nextTick: Vue.nextTick,
    onMounted: (fn) => mounted.push(fn),
    defineProps: () => props,
    defineEmits: () => (event, value) => {
      emitted.push([event, value])
      props.modelValue = value
    },
  }
  const script = descriptor.scriptSetup.content.replace(
    /^import[\s\S]*?from ['"][^'"]+['"]\n/gm,
    '',
  )
  const view = scope.run(() =>
    new Function(
      ...Object.keys(bindings),
      `${script}\nreturn { editing, text, input, editButton, invalid, beginEdit, confirm, finish, cancel }`,
    )(...Object.values(bindings)),
  )
  view.input.value = { focus: () => focus.push('input'), select: () => focus.push('select') }
  view.editButton.value = { $el: { focus: () => focus.push('edit button') } }
  t.after(() => scope.stop())
  return { view, props, mounted, emitted, focus }
}

test('editing focuses/selects the name, confirms trimmed text and returns focus to the pen button', async (t) => {
  const { view, emitted, focus } = setup(t)
  assert.equal(view.editing.value, false)
  await view.beginEdit()
  assert.equal(view.editing.value, true)
  assert.deepEqual(focus, ['input', 'select'])
  view.text.value = '  Updated house  '
  view.confirm()
  await Vue.nextTick()
  assert.deepEqual(emitted, [['update:modelValue', 'Updated house']])
  assert.equal(view.editing.value, false)
  assert.equal(focus.at(-1), 'edit button')
})

test('Escape cancellation retains the name and blank required values stay editable', async (t) => {
  const { view, props, emitted } = setup(t)
  await view.beginEdit()
  view.text.value = 'Not committed'
  view.cancel()
  await Vue.nextTick()
  assert.equal(view.text.value, 'Home')
  assert.equal(props.modelValue, 'Home')
  assert.deepEqual(emitted, [])
  await view.beginEdit()
  view.text.value = '   '
  view.confirm()
  assert.equal(view.invalid.value, true)
  assert.equal(view.editing.value, true)
  assert.deepEqual(emitted, [])
  view.text.value = 'Valid name'
  view.finish()
  assert.deepEqual(emitted, [['update:modelValue', 'Valid name']])
})

test('new names open and focus on mount while disabled editors cannot open', async (t) => {
  const { view, mounted, focus } = setup(t, { modelValue: '', autofocus: true })
  mounted.forEach((fn) => fn())
  await Vue.nextTick()
  assert.equal(view.editing.value, true)
  assert.deepEqual(focus, ['input', 'select'])
  const disabled = setup(t, { disabled: true, autofocus: true })
  disabled.mounted.forEach((fn) => fn())
  await disabled.view.beginEdit()
  assert.equal(disabled.view.editing.value, false)
  assert.deepEqual(disabled.focus, [])
})
