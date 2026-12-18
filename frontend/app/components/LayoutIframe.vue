<script setup lang="ts">
defineProps<{ url: string }>()

const { t } = useI18n()
</script>

<template>
  <iframe
    :src="url"
    :title="t('shell.menus')"
    class="h-full w-full border-0"
    referrerpolicy="no-referrer"
    data-testid="iframe-view"
  />
</template>
