<script setup lang="ts">
import { RolesService, type RolePublic } from '~/client'
import { getApiErrorDetail } from '~/utils/api-error'

const props = defineProps<{
  role: RolePublic | null
}>()

const open = defineModel<boolean>('open', { required: true })

const emit = defineEmits<{
  deleted: []
}>()

const { t } = useI18n()
const toast = useToast()
const deleting = ref(false)

async function onDelete() {
  if (!props.role || deleting.value) return
  deleting.value = true
  try {
    await unwrapRequest(
      RolesService.deleteRole({ path: { id: props.role.id } }),
      t('roles.errors.deleteFailed'),
    )
    toast.add({ title: t('roles.messages.deleted'), color: 'success' })
    open.value = false
    emit('deleted')
  } catch (error) {
    toast.add({
      title: getApiErrorDetail(error) ?? t('roles.errors.operationFailed'),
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
    :title="t('roles.delete.title')"
    :description="t('roles.delete.description')"
    :dismissible="!deleting"
  >
    <template #footer>
      <div class="flex w-full justify-end gap-2">
        <UButton
          color="neutral"
          variant="outline"
          :disabled="deleting"
          :label="t('roles.actions.cancel')"
          @click="open = false"
        />
        <UButton
          color="error"
          variant="solid"
          :loading="deleting"
          :label="t('roles.delete.confirm')"
          @click="onDelete"
        />
      </div>
    </template>
  </UModal>
</template>
