<script setup>
import { Info } from 'lucide-vue-next'
import { ref } from 'vue'
import { TooltipContent, TooltipPortal, TooltipRoot, TooltipTrigger } from 'reka-ui'

defineProps({
  label: { type: String, required: true },
  clickable: { type: Boolean, default: false },
})
const open = ref(false)
</script>

<template>
  <TooltipRoot v-model:open="open" :disable-closing-trigger="clickable">
    <TooltipTrigger as-child>
      <button
        type="button"
        :aria-label="label"
        @click="clickable && (open = true)"
        class="inline-flex size-7 shrink-0 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <Info class="size-4" aria-hidden="true" />
      </button>
    </TooltipTrigger>
    <TooltipPortal>
      <TooltipContent
        side="top"
        :side-offset="6"
        class="z-[60] max-h-[calc(100dvh-2rem)] max-w-xs space-y-2 overflow-y-auto rounded-md border bg-popover px-3 py-2 text-sm text-popover-foreground shadow-md"
      >
        <slot />
      </TooltipContent>
    </TooltipPortal>
  </TooltipRoot>
</template>
