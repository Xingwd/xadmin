<script setup lang="ts">
import type { NuxtError } from '#app'
import { getApiErrorDetail } from '~/utils/api-error'

const { error } = defineProps<{
  error: NuxtError
}>()

const { t } = useI18n()
const statusCode = computed(() => error?.statusCode ?? 404)
const isNotFound = computed(() => statusCode.value === 404)
const title = computed(() => (isNotFound.value ? t('notFound.title') : t('error.title')))
const heading = computed(() => (isNotFound.value ? t('notFound.heading') : t('error.heading')))
const description = computed(() =>
  isNotFound.value ? t('notFound.description') : t('error.description'),
)
const detail = computed(() => {
  if (isNotFound.value) return undefined
  const message = error?.statusMessage || error?.message
  return message ? getApiErrorDetail({ detail: message }) ?? message : undefined
})

async function goHome() {
  await clearError({ redirect: '/' })
}

useSeoMeta({ title: () => `${title.value} - ${t('app.title')}` })
</script>

<template>
  <UApp>
    <NotFound
      :status-code="statusCode"
      :heading="heading"
      :description="description"
      :detail="detail"
      @home="goHome"
    />
  </UApp>
</template>
