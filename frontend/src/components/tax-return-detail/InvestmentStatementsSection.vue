<script setup>
import { Pencil, Trash2 } from 'lucide-vue-next'
import { formatCurrency } from '@/lib/numberFormat.js'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

defineProps({
  statements: {
    type: Array,
    required: true,
  },
  fieldGroups: { type: Array, default: () => [] },
})

defineEmits(['add', 'edit', 'delete'])
</script>

<template>
  <Card class="w-full">
    <CardHeader class="flex flex-row items-center justify-between gap-4">
      <CardTitle>Investment statements</CardTitle>
      <Button @click="$emit('add')">Add an investment tax statement (IFU)</Button>
    </CardHeader>
    <CardContent>
      <div v-if="statements.length === 0" class="text-sm text-muted-foreground">
        No investment tax statements added yet.
      </div>
      <div v-else class="overflow-x-auto">
        <table class="w-full border-collapse text-left text-sm">
          <thead>
            <tr class="border-b">
              <th class="p-3 font-medium">Title</th>
              <th class="p-3"><span class="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="statement in statements" :key="statement.id" class="border-b last:border-0">
              <td class="p-3">
                <p>{{ statement.title }}</p>
                <div class="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground">
                  <template
                    v-for="field in fieldGroups.flatMap((group) => group.fields)"
                    :key="field.key"
                  >
                    <span v-if="statement[field.key] != null"
                      >{{ field.code }}: {{ formatCurrency(statement[field.key]) }}</span
                    >
                  </template>
                </div>
              </td>
              <td class="p-3">
                <span class="flex justify-end gap-1"
                  ><Button
                    variant="ghost"
                    size="icon"
                    aria-label="Edit IFU statement"
                    @click="$emit('edit', statement)"
                    ><Pencil class="h-4 w-4" /></Button
                  ><Button
                    variant="ghost"
                    size="icon"
                    class="text-destructive"
                    aria-label="Delete IFU statement"
                    @click="$emit('delete', statement)"
                    ><Trash2 class="h-4 w-4" /></Button
                ></span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </CardContent>
  </Card>
</template>
