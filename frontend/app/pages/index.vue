<script setup lang="ts">
const { t } = useI18n()
const auth = useAuthStore()

const displayName = computed(
  () => auth.user?.full_name || auth.user?.email || '',
)

async function onLogout() {
  auth.logout()
  await navigateTo('/login')
}
</script>

<template>
  <UContainer class="py-16">
    <UCard>
      <template #header>
        <div class="flex items-center justify-between gap-4">
          <h1 class="text-xl font-semibold">{{ t('app.title') }}</h1>
          <div class="flex items-center gap-2">
            <UColorModeButton />
            <UButton
              color="neutral"
              variant="outline"
              icon="i-lucide-log-out"
              :label="t('home.logout')"
              @click="onLogout"
            />
          </div>
        </div>
      </template>
      <p data-testid="welcome-message" class="text-muted">
        {{ t('home.welcome', { name: displayName }) }}
      </p>
    </UCard>
  </UContainer>
</template>
