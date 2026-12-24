<script setup lang="ts">
import type { NuxtError } from '#app'

const { error } = defineProps<{
  error: NuxtError
}>()

const { t } = useI18n()
const statusCode = computed(() => error?.statusCode ?? 404)

async function goHome() {
  await clearError({ redirect: '/' })
}

useSeoMeta({ title: () => `${t('notFound.title')} - ${t('app.title')}` })
</script>

<template>
  <UApp>
    <div
      data-testid="not-found"
      class="flex min-h-svh flex-col items-center justify-center p-4 text-center"
    >
      <span class="text-6xl font-bold leading-none text-highlighted md:text-8xl">
        {{ statusCode }}
      </span>
      <span class="mt-2 text-2xl font-bold text-highlighted">{{ t('notFound.heading') }}</span>

      <p class="mt-4 max-w-sm text-lg text-muted">{{ t('notFound.description') }}</p>

      <UButton
        class="mt-6"
        icon="i-lucide-house"
        :label="t('notFound.backHome')"
        @click="goHome"
      />
    </div>
  </UApp>
</template>
