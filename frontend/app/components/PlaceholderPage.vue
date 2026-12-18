<script setup lang="ts">
defineProps<{ view: string }>()

const { t } = useI18n()
</script>

<template>
  <div class="p-6">
    <h1 class="text-xl font-semibold text-highlighted">
      {{ t(`modules.${view}`) }}
    </h1>
    <p class="mt-2 text-muted">
      {{ t('placeholder.pending') }}
    </p>
  </div>
</template>
