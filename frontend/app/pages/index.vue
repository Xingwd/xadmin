<script setup lang="ts">
const { t } = useI18n()
</script>

<template>
  <UContainer class="py-16">
    <UCard>
      <template #header>
        <h1 class="text-xl font-semibold">
          {{ t('app.title') }}
        </h1>
      </template>
      <p class="text-muted">
        {{ t('app.skeleton') }}
      </p>
    </UCard>
  </UContainer>
</template>
