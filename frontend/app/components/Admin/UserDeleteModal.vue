<script setup lang="ts">
import { UsersService, type UserPublic } from '~/client'
import { accountErrorKey } from '~/utils/account-error'

const props = defineProps<{
  user: UserPublic | null
}>()

const open = defineModel<boolean>('open', { required: true })

const emit = defineEmits<{
  deleted: []
}>()

const { t } = useI18n()
const toast = useToast()
const deleting = ref(false)

async function onDelete() {
  if (!props.user || deleting.value) return
  deleting.value = true
  try {
    await unwrapRequest(
      UsersService.deleteUser({ path: { user_id: props.user.id } }),
      t('admin.errors.deleteFailed'),
    )
    toast.add({ title: t('admin.messages.deleted'), color: 'success' })
    open.value = false
    emit('deleted')
  } catch (error) {
    toast.add({ title: t(accountErrorKey(error)), color: 'error' })
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="t('admin.delete.title')"
    :description="t('admin.delete.description')"
    :dismissible="!deleting"
  >
    <template #footer>
      <div class="flex w-full justify-end gap-2">
        <UButton
          color="neutral"
          variant="outline"
          :disabled="deleting"
          :label="t('admin.actions.cancel')"
          @click="open = false"
        />
        <UButton
          color="error"
          variant="solid"
          :loading="deleting"
          :label="t('admin.delete.confirm')"
          @click="onDelete"
        />
      </div>
    </template>
  </UModal>
</template>
