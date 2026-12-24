<script setup lang="ts">
import { z } from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import {
  ItemsService,
  type ItemCreate,
  type ItemPublic,
  type ItemUpdate,
} from '~/client'
import { getApiErrorDetail } from '~/utils/api-error'

const props = defineProps<{
  item: ItemPublic | null
}>()

const open = defineModel<boolean>('open', { required: true })

const emit = defineEmits<{
  saved: []
}>()

const { t } = useI18n()
const toast = useToast()

const isEditing = computed(() => props.item !== null)

const schema = computed(() =>
  z.object({
    title: z.string().min(1, { message: t('items.validation.titleRequired') }),
    description: z.string().optional(),
  }),
)

type FormState = {
  title: string
  description: string
}

const state = reactive<FormState>({
  title: '',
  description: '',
})

const saving = ref(false)

watch(
  open,
  (isOpen) => {
    if (!isOpen) return
    state.title = props.item?.title ?? ''
    state.description = props.item?.description ?? ''
  },
  { immediate: true },
)

async function onSubmit(event: FormSubmitEvent<{ title: string; description?: string }>) {
  if (saving.value) return
  saving.value = true
  try {
    if (props.item) {
      const body: ItemUpdate = {
        title: event.data.title,
        description: event.data.description || null,
      }
      await unwrapRequest(
        ItemsService.updateItem({ path: { id: props.item.id }, body }),
        t('items.errors.updateFailed'),
      )
      toast.add({ title: t('items.messages.updated'), color: 'success' })
    } else {
      const body: ItemCreate = {
        title: event.data.title,
        description: event.data.description || null,
      }
      await unwrapRequest(
        ItemsService.createItem({ body }),
        t('items.errors.createFailed'),
      )
      toast.add({ title: t('items.messages.created'), color: 'success' })
    }
    open.value = false
    emit('saved')
  } catch (error) {
    toast.add({
      title: getApiErrorDetail(error) ?? t('items.errors.operationFailed'),
      color: 'error',
    })
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="isEditing ? t('items.edit.title') : t('items.create.title')"
    :description="isEditing ? t('items.edit.description') : t('items.create.description')"
    :dismissible="!saving"
  >
    <template #body>
      <UForm :schema="schema" :state="state" class="flex flex-col gap-4" @submit="onSubmit">
        <UFormField :label="t('items.fields.title')" name="title" required>
          <UInput
            v-model="state.title"
            data-testid="item-title-input"
            :placeholder="t('items.fields.titlePlaceholder')"
            class="w-full"
          />
        </UFormField>

        <UFormField :label="t('items.fields.description')" name="description">
          <UInput
            v-model="state.description"
            data-testid="item-description-input"
            :placeholder="t('items.fields.descriptionPlaceholder')"
            class="w-full"
          />
        </UFormField>

        <div class="flex justify-end gap-2">
          <UButton
            color="neutral"
            variant="outline"
            :disabled="saving"
            :label="t('items.actions.cancel')"
            @click="open = false"
          />
          <UButton
            type="submit"
            :loading="saving"
            :label="t('items.actions.save')"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>
