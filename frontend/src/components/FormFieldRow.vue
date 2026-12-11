<script setup>
defineProps({
  label: { type: String, required: true },
  forId: { type: String, required: true },
})
</script>

<template>
  <div class="grid min-w-0 grid-cols-[minmax(0,2fr)_minmax(0,3fr)] items-center gap-4">
    <label :for="forId" class="min-w-0 text-sm">{{ label }}</label>
    <div class="min-w-0"><slot /></div>
  </div>
</template>
