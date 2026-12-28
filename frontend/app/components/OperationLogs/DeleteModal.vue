<script setup lang="ts">
import { OperationLogsService, type OperationLogPublic } from '~/client'
import { getApiErrorDetail } from '~/utils/api-error'

const props = defineProps<{
  log: OperationLogPublic | null
}>()

const open = defineModel<boolean>('open', { required: true })

const emit = defineEmits<{
  deleted: []
}>()

const { t } = useI18n()
const toast = useToast()
const deleting = ref(false)

async function onDelete() {
  if (!props.log || deleting.value) return
  deleting.value = true
  try {
    await unwrapRequest(
      OperationLogsService.logsDeleteOperationLog({ path: { id: props.log.id } }),
      t('operationLogs.errors.deleteFailed'),
    )
    toast.add({ title: t('operationLogs.messages.deleted'), color: 'success' })
    open.value = false
    emit('deleted')
  } catch (error) {
    toast.add({
      title: getApiErrorDetail(error) ?? t('operationLogs.errors.operationFailed'),
      color: 'error',
    })
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="t('operationLogs.delete.title')"
    :description="t('operationLogs.delete.description')"
    :dismissible="!deleting"
  >
    <template #footer>
      <div class="flex w-full justify-end gap-2">
        <UButton
          color="neutral"
          variant="outline"
          :disabled="deleting"
          :label="t('operationLogs.actions.cancel')"
          @click="open = false"
        />
        <UButton
          color="error"
          variant="solid"
          :loading="deleting"
          :label="t('operationLogs.delete.confirm')"
          data-testid="operation-log-delete-confirm"
          @click="onDelete"
        />
      </div>
    </template>
  </UModal>
</template>
