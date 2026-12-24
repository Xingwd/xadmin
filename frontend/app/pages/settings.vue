<script setup lang="ts">
definePageMeta({ layout: 'default' })

const { t } = useI18n()

const items = computed(() => [
  { label: t('settings.tabs.profile'), value: 'profile', slot: 'profile', icon: 'i-lucide-user' },
  { label: t('settings.tabs.password'), value: 'password', slot: 'password', icon: 'i-lucide-key-round' },
  { label: t('settings.tabs.danger'), value: 'danger', slot: 'danger', icon: 'i-lucide-triangle-alert' },
])

useSeoMeta({
  title: () => `${t('settings.title')} - ${t('app.title')}`,
})
</script>

<template>
  <div class="flex flex-col gap-6">
    <UPageHeader :title="t('settings.title')" :description="t('settings.description')" class="border-b-0 py-0" />

    <UTabs :items="items" :default-value="'profile'" variant="link" class="w-full">
      <template #profile>
        <UserSettingsProfile />
      </template>
      <template #password>
        <UserSettingsPassword />
      </template>
      <template #danger>
        <UserSettingsDangerZone />
      </template>
    </UTabs>
  </div>
</template>
