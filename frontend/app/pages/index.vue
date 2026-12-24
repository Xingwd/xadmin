<script setup lang="ts">
definePageMeta({ layout: 'default' })

const { t } = useI18n()
const auth = useAuthStore()

const displayName = computed(
  () => auth.user?.full_name || auth.user?.email || '',
)

useSeoMeta({ title: () => `${t('shell.nav.dashboard')} - ${t('app.title')}` })
</script>

<template>
  <div class="space-y-1">
    <h1 data-testid="welcome-message" class="truncate text-2xl font-semibold text-highlighted">
      {{ t('home.greeting', { name: displayName }) }}
    </h1>
    <p class="text-muted">{{ t('home.subtitle') }}</p>
  </div>
</template>
