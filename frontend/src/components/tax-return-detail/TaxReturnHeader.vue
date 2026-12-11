<script setup>
import { Settings } from 'lucide-vue-next'
import { Button } from '@/components/ui/button'

defineProps({
  year: {
    type: [Number, String],
    required: true,
  },
})

defineEmits(['edit-settings'])
</script>

<template>
  <div class="mb-8 flex flex-wrap items-center justify-between gap-4">
    <div>
      <h1 class="text-3xl font-bold">Tax return {{ year }}</h1>
      <p class="mt-1 text-sm text-muted-foreground">
        Filing year {{ year }} · income and income-tax donations paid in {{ Number(year) - 1 }}
      </p>
    </div>
    <div class="flex items-center gap-2">
      <slot />
      <Button
        variant="outline"
        size="icon"
        aria-label="Edit tax return settings"
        @click="$emit('edit-settings')"
      >
        <Settings class="h-4 w-4" />
      </Button>
    </div>
  </div>
</template>
