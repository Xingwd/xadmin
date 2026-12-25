<script setup lang="ts">
import { z } from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import {
  MenusService,
  PermissionsService,
  type MenuOption,
  type PermissionCreate,
  type PermissionPublic,
  type PermissionUpdate,
} from '~/client'
import { getApiErrorDetail } from '~/utils/api-error'

const props = defineProps<{
  permission: PermissionPublic | null
}>()

const open = defineModel<boolean>('open', { required: true })

const emit = defineEmits<{
  saved: []
}>()

const { t } = useI18n()
const toast = useToast()

const isEditing = computed(() => props.permission !== null)
const saving = ref(false)

const menuLoading = ref(false)
const menuError = ref(false)
const menuOptions = ref<MenuOption[]>([])

const CODE_PATTERN = /^[a-z][a-z0-9-]*(:[a-z][a-z0-9-]*){2}$/

// reka-ui Select 保留空字符串作为清除值，未分组用哨兵值表示
const UNGROUPED = '__ungrouped__'

const schema = computed(() =>
  z.object({
    code: z
      .string()
      .min(1, { message: t('permissions.validation.codeRequired') })
      .regex(CODE_PATTERN, { message: t('permissions.validation.codePattern') }),
    title: z.string().min(1, { message: t('permissions.validation.titleRequired') }),
    description: z.string().optional(),
    menuId: z.string(),
  }),
)

type FormState = {
  code: string
  title: string
  description: string
  menuId: string
}

const state = reactive<FormState>({
  code: '',
  title: '',
  description: '',
  menuId: UNGROUPED,
})

const menuItems = computed(() => [
  { label: t('permissions.fields.ungrouped'), value: UNGROUPED },
  ...menuOptions.value.map((menu) => ({ label: menu.title, value: menu.id })),
])

async function loadMenuOptions() {
  menuLoading.value = true
  menuError.value = false
  try {
    const result = await MenusService.readMenuOptions()
    if (!result.response?.ok || !result.data) {
      throw result.error ?? new Error('Failed to load menu options')
    }
    menuOptions.value = result.data
  } catch {
    menuError.value = true
    menuOptions.value = []
  } finally {
    menuLoading.value = false
  }
}

function resetForm() {
  state.code = props.permission?.code ?? ''
  state.title = props.permission?.title ?? ''
  state.description = props.permission?.description ?? ''
  state.menuId = props.permission?.menu_id ?? UNGROUPED
}

watch(
  open,
  (isOpen) => {
    if (!isOpen) return
    resetForm()
    menuError.value = false
    void loadMenuOptions()
  },
  { immediate: true },
)

async function onSubmit(event: FormSubmitEvent<z.output<typeof schema.value>>) {
  if (saving.value) return
  saving.value = true
  try {
    const data = event.data
    const menuId = data.menuId === UNGROUPED ? null : data.menuId
    if (props.permission) {
      const body: PermissionUpdate = {
        title: data.title,
        description: data.description || null,
      }
      // 菜单选项加载失败时省略 menu_id，保留原有所属菜单
      if (!menuError.value) {
        body.menu_id = menuId
      }
      await unwrapRequest(
        PermissionsService.updatePermission({
          path: { id: props.permission.id },
          body,
        }),
        t('permissions.errors.operationFailed'),
      )
      toast.add({ title: t('permissions.messages.updated'), color: 'success' })
    } else {
      const body: PermissionCreate = {
        code: data.code,
        title: data.title,
        description: data.description || null,
        menu_id: menuId,
      }
      await unwrapRequest(
        PermissionsService.createPermission({ body }),
        t('permissions.errors.operationFailed'),
      )
      toast.add({ title: t('permissions.messages.created'), color: 'success' })
    }
    open.value = false
    emit('saved')
  } catch (error) {
    toast.add({
      title: getApiErrorDetail(error) ?? t('permissions.errors.operationFailed'),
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
    :title="isEditing ? t('permissions.edit.title') : t('permissions.create.title')"
    :description="
      isEditing ? t('permissions.edit.description') : t('permissions.create.description')
    "
    :dismissible="!saving"
  >
    <template #body>
      <UForm :schema="schema" :state="state" class="flex flex-col gap-4" @submit="onSubmit">
        <UFormField
          :label="t('permissions.fields.code')"
          name="code"
          :help="t('permissions.fields.codeHelp')"
          required
        >
          <UInput
            v-model="state.code"
            data-testid="permission-code-input"
            :placeholder="t('permissions.fields.codePlaceholder')"
            :disabled="isEditing"
            class="w-full"
          />
        </UFormField>

        <UFormField :label="t('permissions.fields.title')" name="title" required>
          <UInput
            v-model="state.title"
            data-testid="permission-title-input"
            :placeholder="t('permissions.fields.title')"
            class="w-full"
          />
        </UFormField>

        <UFormField :label="t('permissions.fields.description')" name="description">
          <UTextarea
            v-model="state.description"
            data-testid="permission-description-input"
            :placeholder="t('permissions.fields.description')"
            :rows="3"
            class="w-full"
          />
        </UFormField>

        <UFormField :label="t('permissions.fields.menu')" name="menuId">
          <USelect
            v-model="state.menuId"
            :items="menuItems"
            value-key="value"
            :loading="menuLoading"
            :disabled="menuLoading || menuError"
            data-testid="permission-menu-select"
            class="w-full"
          />
          <template #help>
            <span v-if="menuError" data-testid="permission-menu-error">
              {{ t('permissions.errors.menuOptionsFailed') }}
            </span>
            <span v-else>{{ t('permissions.fields.menuHelp') }}</span>
          </template>
        </UFormField>

        <div class="flex justify-end gap-2">
          <UButton
            color="neutral"
            variant="outline"
            :disabled="saving"
            :label="t('permissions.actions.cancel')"
            @click="open = false"
          />
          <UButton
            type="submit"
            :loading="saving"
            :disabled="menuLoading"
            :label="t('permissions.actions.save')"
            data-testid="permission-save-button"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>
