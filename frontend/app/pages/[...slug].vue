<script setup lang="ts">
const { t } = useI18n()

definePageMeta({ layout: false })

useSeoMeta({ title: () => `${t('notFound.title')} - ${t('app.title')}` })
</script>

<template>
  <div
    data-testid="not-found"
    class="flex min-h-svh flex-col items-center justify-center p-4 text-center"
  >
    <span class="text-6xl font-bold leading-none text-highlighted md:text-8xl">
      404
    </span>
    <span class="mt-2 text-2xl font-bold text-highlighted">{{ t('notFound.heading') }}</span>

    <p class="mt-4 max-w-sm text-lg text-muted">{{ t('notFound.description') }}</p>

    <UButton to="/" class="mt-6" :icon="'i-lucide-house'" :label="t('notFound.backHome')" />
  </div>
</template>
