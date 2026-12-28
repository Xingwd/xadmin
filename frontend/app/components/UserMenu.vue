<script setup lang="ts">
import type { DropdownMenuItem } from '@nuxt/ui'

const props = defineProps<{
  collapsed?: boolean
}>()

const { t } = useI18n()
const auth = useAuthStore()
const { pathForCode } = useMenus()

const settingsPath = computed(
  () => pathForCode('routine.user-info') ?? '/routine/user-info',
)

const avatarText = computed(() => {
  const name = auth.user?.full_name || auth.user?.email || '?'
  return name
    .split(' ')
    .slice(0, 2)
    .map((word) => word[0])
    .join('')
    .toUpperCase()
})

const items = computed<DropdownMenuItem[][]>(() => [
  [
    {
      type: 'label',
      label: auth.user?.full_name || auth.user?.email || '',
      description: auth.user?.email,
    },
  ],
  [
    {
      label: t('shell.user.settings'),
      icon: 'i-lucide-settings',
      to: settingsPath.value,
    },
    {
      label: t('shell.user.logout'),
      icon: 'i-lucide-log-out',
      onSelect: onLogout,
    },
  ],
])

async function onLogout() {
  auth.logout()
  await navigateTo('/login')
}
</script>

<template>
  <UDropdownMenu
    :items="items"
    :content="{ side: 'top', align: 'start' }"
    :ui="{ content: 'w-60' }"
  >
    <UButton
      color="neutral"
      variant="ghost"
      :square="props.collapsed"
      :block="!props.collapsed"
      data-testid="user-menu"
      :aria-label="t('shell.user.menuLabel')"
      class="gap-2"
      :class="props.collapsed ? '' : 'justify-start px-1.5 py-2'"
    >
      <UAvatar :text="avatarText" size="sm" />
      <template v-if="!props.collapsed">
        <span class="flex min-w-0 flex-1 flex-col items-start text-start">
          <span class="w-full truncate text-sm font-medium text-highlighted">
            {{ auth.user?.full_name || auth.user?.email }}
          </span>
          <span class="w-full truncate text-xs text-muted">
            {{ auth.user?.email }}
          </span>
        </span>
        <UIcon name="i-lucide-chevron-down" class="size-4 shrink-0 text-dimmed" />
      </template>
    </UButton>
  </UDropdownMenu>
</template>
