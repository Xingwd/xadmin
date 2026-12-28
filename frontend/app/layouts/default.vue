<script setup lang="ts">
const { t } = useI18n()
const { currentMenu } = useMenus()

const pageTitle = computed(() => currentMenu.value?.title ?? t('app.title'))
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
