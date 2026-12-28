<script setup lang="ts">
const { t } = useI18n()
const { navItems } = useMenus()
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
