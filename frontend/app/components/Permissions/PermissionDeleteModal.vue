<script setup lang="ts">
import { PermissionsService, type PermissionPublic } from '~/client'
import { getApiErrorDetail } from '~/utils/api-error'

const props = defineProps<{
  permission: PermissionPublic | null
}>()

const open = defineModel<boolean>('open', { required: true })

const emit = defineEmits<{
  deleted: []
}>()

const { t } = useI18n()
const toast = useToast()
const deleting = ref(false)

async function onDelete() {
  if (!props.permission || deleting.value) return
  deleting.value = true
  try {
    await unwrapRequest(
      PermissionsService.deletePermission({ path: { id: props.permission.id } }),
      t('permissions.errors.deleteFailed'),
    )
    toast.add({ title: t('permissions.messages.deleted'), color: 'success' })
    open.value = false
    emit('deleted')
  } catch (error) {
    toast.add({
      title: getApiErrorDetail(error) ?? t('permissions.errors.operationFailed'),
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
    :title="t('permissions.delete.title')"
    :description="t('permissions.delete.description')"
    :dismissible="!deleting"
  >
    <template #footer>
      <div class="flex w-full justify-end gap-2">
        <UButton
          color="neutral"
          variant="outline"
          :disabled="deleting"
          :label="t('permissions.actions.cancel')"
          @click="open = false"
        />
        <UButton
          color="error"
          variant="solid"
          :loading="deleting"
          :label="t('permissions.delete.confirm')"
          data-testid="permission-delete-confirm"
          @click="onDelete"
        />
      </div>
    </template>
  </UModal>
</template>
