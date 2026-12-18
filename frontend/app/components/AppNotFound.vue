<script setup lang="ts">
const { t } = useI18n()
const router = useRouter()

function goHome() {
  void router.push('/')
}
</script>

<template>
  <div class="flex h-full items-center justify-center p-6">
    <UAlert
      color="error"
      icon="i-lucide-map-pin-off"
      :title="t('notFound.title')"
      :description="t('notFound.description')"
      data-testid="not-found"
    >
      <template #actions>
        <UButton
          color="neutral"
          variant="outline"
          :label="t('common.backHome')"
          @click="goHome"
        />
      </template>
    </UAlert>
  </div>
</template>
