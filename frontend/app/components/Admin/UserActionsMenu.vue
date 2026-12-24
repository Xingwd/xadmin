<script setup lang="ts">
import type { UserPublic } from '~/client'

const { user } = defineProps<{
  user: UserPublic
}>()

const emit = defineEmits<{
  edit: [user: UserPublic]
  delete: [user: UserPublic]
}>()

const { t } = useI18n()

const items = computed(() => [
  [
    {
      label: t('admin.actions.edit'),
      icon: 'i-lucide-pencil',
      onSelect: () => emit('edit', user),
    },
    {
      label: t('admin.actions.delete'),
      icon: 'i-lucide-trash-2',
      color: 'error' as const,
      onSelect: () => emit('delete', user),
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
      :aria-label="t('admin.actions.label')"
    />
  </UDropdownMenu>
</template>
