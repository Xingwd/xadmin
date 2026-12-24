<script setup lang="ts">
const { t } = useI18n()
</script>

<template>
  <div class="flex min-h-svh items-center justify-center bg-muted p-6">
    <UCard class="w-full max-w-sm">
      <template #header>
        <div class="flex items-center justify-between">
          <span class="text-lg font-semibold">{{ t('app.title') }}</span>
          <UColorModeButton />
        </div>
      </template>
      <div class="space-y-6">
        <slot />
      </div>
    </UCard>
  </div>
</template>
