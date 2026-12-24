<script setup lang="ts">
import type { ItemPublic } from '~/client'

const { item } = defineProps<{
  item: ItemPublic
}>()

const emit = defineEmits<{
  edit: [item: ItemPublic]
  delete: [item: ItemPublic]
}>()

const { t } = useI18n()

const items = computed(() => [
  [
    {
      label: t('items.actions.edit'),
      icon: 'i-lucide-pencil',
      onSelect: () => emit('edit', item),
    },
    {
      label: t('items.actions.delete'),
      icon: 'i-lucide-trash-2',
      color: 'error' as const,
      onSelect: () => emit('delete', item),
    },
  ],
])
</script>

<template>
  <UDropdownMenu :items="items" :content="{ align: 'end' }">
    <UButton
      color="neutral"
      variant="ghost"
      icon="i-lucide-ellipsis-vertical"
      :aria-label="t('items.actions.label')"
    />
  </UDropdownMenu>
</template>
