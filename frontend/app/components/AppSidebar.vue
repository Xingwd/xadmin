<script setup lang="ts">
import { PERMISSIONS } from '~/utils/permissions'

type NavItem = {
  label: string
  icon: string
  to: string
  exact: boolean
}

const { t } = useI18n()
const { hasPermission } = usePermission()

const navItems = computed<NavItem[]>(() => {
  const items: NavItem[] = [
    { label: t('shell.nav.dashboard'), icon: 'i-lucide-house', to: '/', exact: true },
    { label: t('shell.nav.items'), icon: 'i-lucide-briefcase', to: '/items', exact: true },
  ]
  if (hasPermission(PERMISSIONS.SYSTEM_ROLE_READ)) {
    items.push({
      label: t('shell.nav.roles'),
      icon: 'i-lucide-shield',
      to: '/system/roles',
      exact: true,
    })
  }
  if (hasPermission(PERMISSIONS.SYSTEM_PERMISSION_READ)) {
    items.push({
      label: t('shell.nav.permissions'),
      icon: 'i-lucide-lock',
      to: '/system/permissions',
      exact: true,
    })
  }
  if (hasPermission(PERMISSIONS.SYSTEM_USER_READ)) {
    items.push({
      label: t('shell.nav.admin'),
      icon: 'i-lucide-users',
      to: '/admin',
      exact: true,
    })
  }
  items.push({
    label: t('shell.nav.settings'),
    icon: 'i-lucide-settings',
    to: '/settings',
    exact: true,
  })
  return items
})
</script>

<template>
  <UDashboardSidebar
    collapsible
    :default-size="18"
    :min-size="14"
    :max-size="28"
    :ui="{ root: 'bg-elevated/50' }"
  >
    <template #header="{ collapsed }">
      <div class="flex min-w-0 items-center gap-2 px-1">
        <UIcon name="i-lucide-layout-dashboard" class="size-6 shrink-0 text-primary" />
        <span v-if="!collapsed" class="truncate font-semibold text-highlighted">
          {{ t('app.title') }}
        </span>
      </div>
    </template>

    <template #default="{ collapsed }">
      <UNavigationMenu
        :items="navItems"
        orientation="vertical"
        :collapsed="collapsed"
        tooltip
        :aria-label="t('shell.nav.label')"
        :ui="{ link: 'py-1.5 px-2.5' }"
      />
    </template>

    <template #footer="{ collapsed }">
      <div class="flex w-full items-center" :class="collapsed ? 'justify-center' : ''">
        <UserMenu :collapsed="collapsed" :class="collapsed ? '' : 'min-w-0 flex-1'" />
      </div>
    </template>
  </UDashboardSidebar>
</template>
