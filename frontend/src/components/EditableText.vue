<script setup>
import { nextTick, onMounted, ref, watch } from 'vue'
import { Check, Pencil } from 'lucide-vue-next'
import { Button } from '@/components/ui/button'

const props = defineProps({
  modelValue: { type: String, default: '' },
  label: { type: String, required: true },
  placeholder: { type: String, default: 'Untitled' },
  maxlength: { type: Number, default: 256 },
  required: Boolean,
  disabled: Boolean,
  autofocus: Boolean,
})
const emit = defineEmits(['update:modelValue'])
const editing = ref(false)
const text = ref(props.modelValue)
const input = ref(null)
const editButton = ref(null)
const invalid = ref(false)

watch(
  () => props.modelValue,
  (value) => {
    text.value = value
  },
)
const beginEdit = async () => {
  if (props.disabled) return
  text.value = props.modelValue
  invalid.value = false
  editing.value = true
  await nextTick()
  input.value?.focus()
  input.value?.select()
}
const finish = () => {
  if (!editing.value) return
  if (props.required && !text.value.trim()) {
    invalid.value = true
    return
  }
  emit('update:modelValue', text.value.trim())
  editing.value = false
  invalid.value = false
}
const restoreFocus = async () => {
  await nextTick()
  editButton.value?.$el?.focus()
}
const confirm = () => {
  finish()
  if (!editing.value) void restoreFocus()
  else input.value?.focus()
}
const cancel = () => {
  text.value = props.modelValue
  editing.value = false
  invalid.value = false
  void restoreFocus()
}
onMounted(() => {
  if (props.autofocus || (props.required && !props.modelValue.trim())) void beginEdit()
})
</script>

<template>
  <div class="min-w-0">
    <div class="flex min-h-9 min-w-0 items-center gap-1">
      <input
        v-if="editing"
        ref="input"
        v-model="text"
        :aria-label="label"
        :aria-invalid="invalid || undefined"
        :placeholder="placeholder"
        :maxlength="maxlength"
        :required="required"
        :disabled="disabled"
        class="h-9 w-full min-w-0 rounded-md border border-input bg-transparent px-3 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50"
        @blur="finish"
        @keydown.enter.prevent.stop="confirm"
        @keydown.esc.prevent.stop="cancel"
      />
      <span v-else class="min-w-0 break-words font-medium">{{ modelValue || placeholder }}</span>
      <Button
        v-if="editing"
        type="button"
        variant="ghost"
        size="icon"
        class="shrink-0"
        :aria-label="`Finish editing ${label.toLowerCase()}`"
        :disabled="disabled"
        @pointerdown.prevent
        @click="confirm"
        ><Check class="size-4" aria-hidden="true"
      /></Button>
      <Button
        v-else
        ref="editButton"
        type="button"
        variant="ghost"
        size="icon"
        class="shrink-0"
        :aria-label="`Edit ${label.toLowerCase()}`"
        :disabled="disabled"
        @click="beginEdit"
        ><Pencil class="size-4" aria-hidden="true"
      /></Button>
    </div>
    <p v-if="invalid" role="alert" class="mt-1 text-sm text-destructive">
      {{ label }} is required.
    </p>
  </div>
</template>
