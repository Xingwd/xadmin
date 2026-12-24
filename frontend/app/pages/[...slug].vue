<script setup lang="ts">
const { t } = useI18n()

definePageMeta({ layout: false })

useSeoMeta({ title: () => `${t('notFound.title')} - ${t('app.title')}` })
</script>

<template>
  <NotFound to="/" />
</template>
