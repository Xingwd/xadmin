<script setup lang="ts">
import { accountErrorKey } from '~/utils/account-error'

const { t } = useI18n()
const auth = useAuthStore()
const toast = useToast()

const open = ref(false)
const deleting = ref(false)

async function onDelete() {
  if (deleting.value) return
  deleting.value = true
  try {
    await auth.deleteMe()
    open.value = false
    toast.add({ title: t('settings.danger.success'), color: 'success' })
    auth.logout()
    await navigateTo('/login')
  } catch (error) {
    toast.add({ title: t(accountErrorKey(error)), color: 'error' })
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <div class="mt-4 max-w-md rounded-lg border border-error/50 p-4">
    <h2 class="font-semibold text-error">{{ t('settings.danger.heading') }}</h2>
    <p class="mt-1 text-sm text-muted">{{ t('settings.danger.description') }}</p>

    <UModal
      v-model:open="open"
      :title="t('settings.danger.confirmTitle')"
      :description="t('settings.danger.confirmDescription')"
      :dismissible="!deleting"
    >
      <UButton
        color="error"
        variant="solid"
        class="mt-3"
        :label="t('settings.danger.button')"
      />

      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton
            color="neutral"
            variant="outline"
            :disabled="deleting"
            :label="t('settings.danger.cancel')"
            @click="open = false"
          />
          <UButton
            color="error"
            variant="solid"
            :loading="deleting"
            :label="t('settings.danger.confirm')"
            @click="onDelete"
          />
        </div>
      </template>
    </UModal>
  </div>
</template>
