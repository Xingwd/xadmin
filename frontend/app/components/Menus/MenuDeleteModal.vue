<script setup lang="ts">
import { MenusService, type MenuTreePublic } from '~/client'
import { getApiErrorDetail } from '~/utils/api-error'

const props = defineProps<{
  menu: MenuTreePublic | null
}>()

const open = defineModel<boolean>('open', { required: true })

const emit = defineEmits<{
  deleted: []
}>()

const { t } = useI18n()
const toast = useToast()
const deleting = ref(false)

async function onDelete() {
  if (!props.menu || deleting.value) return
  deleting.value = true
  try {
    await unwrapRequest(
      MenusService.deleteMenu({ path: { id: props.menu.id } }),
      t('menus.errors.deleteFailed'),
    )
    toast.add({ title: t('menus.messages.deleted'), color: 'success' })
    open.value = false
    emit('deleted')
  } catch (error) {
    toast.add({
      title: getApiErrorDetail(error) ?? t('menus.errors.operationFailed'),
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
    :title="t('menus.delete.title')"
    :description="t('menus.delete.description')"
    :dismissible="!deleting"
  >
    <template #footer>
      <div class="flex w-full justify-end gap-2">
        <UButton
          color="neutral"
          variant="outline"
          :disabled="deleting"
          :label="t('menus.actions.cancel')"
          @click="open = false"
        />
        <UButton
          color="error"
          variant="solid"
          :loading="deleting"
          :label="t('menus.delete.confirm')"
          data-testid="menu-delete-confirm"
          @click="onDelete"
        />
      </div>
    </template>
  </UModal>
</template>
