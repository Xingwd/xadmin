<script setup lang="ts">
import type { FormSubmitEvent } from '@nuxt/ui'
import { z } from 'zod'
import type { MenuOption, PermissionCreate, PermissionPublic, PermissionUpdate } from '~/client'
import { MenusService, PermissionsService } from '~/client'
import { getApiErrorMessage } from '~/utils/session'

interface PermissionFormState {
  code: string
  title: string
  description: string
  menu_id: string | null
}

interface MenuGroupOption {
  id: string
  label: string
  code: string
}

const CODE_PATTERN = /^[a-z][a-z0-9-]*(:[a-z][a-z0-9-]*){2}$/

const props = defineProps<{
  open: boolean
  permission: PermissionPublic | null
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  'saved': []
}>()

const { t } = useI18n()
const toast = useToast()
const { can } = usePermission()

const formRef = useTemplateRef('formRef')
const formId = 'permission-form'

const state = reactive<PermissionFormState>({
  code: '',
  title: '',
  description: '',
  menu_id: null,
})

const submitting = ref(false)

// #45：菜单分组候选一次全量加载；pending 时禁用下拉；error 时字段下方显示 UAlert + 重试，
// 并保留已有 menu_id（由已选权限的 menu_title 合并进选项回显）。
const {
  data: menuOptions,
  status: menusStatus,
  error: menusError,
  refresh: refreshMenus,
} = useAsyncData(
  'system-permissions:form-menus',
  () => MenusService.readMenuOptions(),
  { immediate: false, default: () => [] as MenuOption[] },
)

const menusLoading = computed(() =>
  menusStatus.value === 'pending' || menusStatus.value === 'idle',
)
const menusErrorMessage = computed(() =>
  menusStatus.value === 'error'
    ? getApiErrorMessage(menusError.value) || t('system.permissions.form.menuGroupLoadFailed')
    : '',
)

const isEdit = computed(() => props.permission !== null)
const isSystemPermission = computed(() => props.permission?.origin === 'system')
const canSave = computed(() =>
  isEdit.value ? can('system:permission:update') : can('system:permission:create'),
)

const schema = computed(() => z.object({
  code: z.string()
    .min(1, t('system.permissions.form.codeRequired'))
    .regex(CODE_PATTERN, t('system.permissions.form.codeFormat')),
  title: z.string()
    .refine(value => value.trim().length > 0, t('system.permissions.form.titleRequired'))
    .refine(value => value.trim().length <= 100, t('system.permissions.form.titleMax')),
  description: z.string(),
  menu_id: z.string().nullable(),
}))

// 加载到的菜单候选 + 当前权限已有分组合并去重，保证回显为菜单标题且加载失败时不清空已有分组。
const menuGroupOptions = computed<MenuGroupOption[]>(() => {
  const merged = new Map<string, MenuGroupOption>()
  const current = props.permission
  if (current?.menu_id) {
    merged.set(current.menu_id, {
      id: current.menu_id,
      label: current.menu_title || current.menu_id,
      code: '',
    })
  }
  for (const menu of menuOptions.value) {
    merged.set(menu.id, { id: menu.id, label: menu.title, code: menu.code })
  }
  return [...merged.values()]
})

const codeHelp = computed(() => {
  if (isSystemPermission.value) return t('system.permissions.form.systemCodeHelp')
  if (isEdit.value) return t('system.permissions.form.codeReadonlyHelp')
  return t('system.permissions.form.codeHelp')
})

const open = computed({
  get: () => props.open,
  set: (value: boolean) => emit('update:open', value),
})

const modalTitle = computed(() =>
  isEdit.value ? t('system.permissions.form.editTitle') : t('system.permissions.form.addTitle'),
)

function resetState() {
  const permission = props.permission
  state.code = permission?.code ?? ''
  state.title = permission?.title ?? ''
  state.description = permission?.description ?? ''
  state.menu_id = permission?.menu_id ?? null
}

watch(() => props.open, async (isOpen) => {
  if (!isOpen) return
  resetState()
  await nextTick()
  formRef.value?.clear()
  void refreshMenus()
})

async function onSubmit(event: FormSubmitEvent<PermissionFormState>) {
  if (submitting.value || !canSave.value) return
  submitting.value = true
  const data = event.data
  const description = data.description.trim() || null
  const menuId = data.menu_id ?? null
  const editing = props.permission
  try {
    if (editing) {
      const body: PermissionUpdate = {
        title: data.title.trim(),
        description,
        menu_id: menuId,
      }
      await PermissionsService.updatePermission({ path: { id: editing.id }, body })
    }
    else {
      const body: PermissionCreate = {
        code: data.code.trim(),
        title: data.title.trim(),
        description,
        menu_id: menuId,
      }
      await PermissionsService.createPermission({ body })
    }
    toast.add({
      title: t(editing ? 'system.permissions.toast.updated' : 'system.permissions.toast.created'),
      color: 'success',
      icon: 'i-lucide-circle-check',
    })
    emit('saved')
    open.value = false
  }
  catch (error) {
    const message = getApiErrorMessage(error)
    toast.add({
      title: t('system.permissions.toast.saveFailed', { message }),
      color: 'error',
      icon: 'i-lucide-circle-alert',
    })
  }
  finally {
    submitting.value = false
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="modalTitle"
    :dismissible="!submitting"
  >
    <template #body>
      <UForm
        :id="formId"
        ref="formRef"
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UFormField
          :label="t('system.permissions.form.code')"
          name="code"
          :required="!isEdit"
          :help="codeHelp"
        >
          <UInput
            v-model="state.code"
            autocomplete="off"
            :disabled="isEdit"
            :placeholder="t('system.permissions.form.codePlaceholder')"
            class="w-full"
          />
        </UFormField>

        <UFormField
          :label="t('system.permissions.form.title')"
          name="title"
          required
        >
          <UInput
            v-model="state.title"
            autocomplete="off"
            :placeholder="t('system.permissions.form.titlePlaceholder')"
            class="w-full"
          />
        </UFormField>

        <UFormField
          :label="t('system.permissions.form.description')"
          name="description"
        >
          <UTextarea
            v-model="state.description"
            :placeholder="t('system.permissions.form.descriptionPlaceholder')"
            :rows="2"
            class="w-full"
          />
        </UFormField>

        <UFormField
          :label="t('system.permissions.form.menuGroup')"
          name="menu_id"
          :help="t('system.permissions.form.menuGroupHelp')"
        >
          <USelectMenu
            v-model="state.menu_id"
            :items="menuGroupOptions"
            clear
            value-key="id"
            label-key="label"
            :filter-fields="['label', 'code']"
            :loading="menusLoading"
            :disabled="menusLoading"
            :placeholder="menusLoading
              ? t('system.permissions.form.menuGroupLoading')
              : t('system.permissions.form.menuGroupPlaceholder')"
            class="w-full"
            data-testid="permission-form-menu-group"
          />
          <div
            v-if="menusErrorMessage"
            class="mt-2"
          >
            <UAlert
              color="error"
              variant="subtle"
              icon="i-lucide-circle-alert"
              :title="t('system.permissions.form.menuGroupLoadFailed')"
              :description="menusErrorMessage"
              data-testid="permission-form-menu-group-error"
            >
              <template #actions>
                <UButton
                  color="error"
                  variant="outline"
                  size="xs"
                  :label="t('system.permissions.form.menuGroupRetry')"
                  @click="refreshMenus()"
                />
              </template>
            </UAlert>
          </div>
        </UFormField>
      </UForm>
    </template>

    <template #footer>
      <div class="flex w-full justify-end gap-2">
        <UButton
          color="neutral"
          variant="outline"
          :label="t('common.cancel')"
          :disabled="submitting"
          @click="open = false"
        />
        <UButton
          v-if="canSave"
          type="submit"
          :form="formId"
          :loading="submitting"
          :label="submitting ? t('common.saving') : t('common.save')"
        />
      </div>
    </template>
  </UModal>
</template>
