<script setup lang="ts">
import { ItemsService, type ItemPublic } from '~/client'
import { getApiErrorDetail } from '~/utils/api-error'

const props = defineProps<{
  item: ItemPublic | null
}>()

const open = defineModel<boolean>('open', { required: true })

const emit = defineEmits<{
  deleted: []
}>()

const { t } = useI18n()
const toast = useToast()
const deleting = ref(false)

async function onDelete() {
  if (!props.item || deleting.value) return
  deleting.value = true
  try {
    await unwrapRequest(
      ItemsService.deleteItem({ path: { id: props.item.id } }),
      t('items.errors.deleteFailed'),
    )
    toast.add({ title: t('items.messages.deleted'), color: 'success' })
    open.value = false
    emit('deleted')
  } catch (error) {
    toast.add({
      title: getApiErrorDetail(error) ?? t('items.errors.operationFailed'),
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
    :title="t('items.delete.title')"
    :description="t('items.delete.description')"
    :dismissible="!deleting"
  >
    <template #footer>
      <div class="flex w-full justify-end gap-2">
        <UButton
          color="neutral"
          variant="outline"
          :disabled="deleting"
          :label="t('items.actions.cancel')"
          @click="open = false"
        />
        <UButton
          color="error"
          variant="solid"
          :loading="deleting"
          :label="t('items.delete.confirm')"
          @click="onDelete"
        />
      </div>
    </template>
  </UModal>
</template>
