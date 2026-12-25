<script setup lang="ts">
const { t } = useI18n()
const route = useRoute()

const pageTitle = computed(() => {
  const titles: Record<string, string> = {
    '/': t('shell.nav.dashboard'),
    '/items': t('shell.nav.items'),
    '/admin': t('shell.nav.admin'),
    '/system/roles': t('shell.nav.roles'),
    '/system/permissions': t('shell.nav.permissions'),
    '/settings': t('shell.user.settings'),
  }
  return titles[route.path] ?? t('app.title')
})
</script>

<template>
  <UDashboardGroup storage="local">
    <AppSidebar />

    <UDashboardPanel id="main">
      <template #header>
        <UDashboardNavbar :title="pageTitle" :as="{ root: 'header', title: 'div' }">
          <template #right>
            <UColorModeButton data-testid="theme-button" />
          </template>
        </UDashboardNavbar>
      </template>

      <template #body>
        <div class="mx-auto w-full max-w-6xl">
          <slot />
        </div>
      </template>
    </UDashboardPanel>
  </UDashboardGroup>
</template>
