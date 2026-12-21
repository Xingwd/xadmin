<script setup lang="ts">
import type { FormSubmitEvent } from '@nuxt/ui'
import { z } from 'zod'
import type {
  MenuCreate,
  MenuItemType,
  MenuOption,
  MenuTreePublic,
  MenuUpdate,
  PermissionOption,
} from '~/client'
import { MenusService, PermissionsService } from '~/client'
import { LUCIDE_ICON_OPTIONS } from '~/utils/icon-options'
import { getApiErrorMessage } from '~/utils/session'

type MenuTypeValue = 'dir' | MenuItemType

interface MenuFormState {
  parent_id: string | null
  title: string
  code: string
  menu_item_type: MenuTypeValue
  path: string
  component: string
  url: string
  icon: string | null
  visibility_permission_id: string | null
  remark: string
  weight: number
  cache: boolean
  status: boolean
}

interface SelectOption {
  id: string
  label: string
  code?: string
}

const props = defineProps<{
  open: boolean
  menu: MenuTreePublic | null
  parentTitle?: string
  visibilityPermissionLabel?: string
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  'saved': []
}>()

const { t } = useI18n()
const toast = useToast()
const { can } = usePermission()

const formRef = useTemplateRef('formRef')
const formId = 'menu-form'

const state = reactive<MenuFormState>({
  parent_id: null,
  title: '',
  code: '',
  menu_item_type: 'dir',
  path: '',
  component: '',
  url: '',
  icon: null,
  visibility_permission_id: null,
  remark: '',
  weight: 0,
  cache: false,
  status: true,
})

const submitting = ref(false)

// #45：父级与可见性权限候选一次全量加载；pending 禁用下拉；error 显示 UAlert + 重试，
// 并保留已有 ID（由页面传入的标题合并进选项回显）。
const {
  data: menuOptions,
  status: parentOptionsStatus,
  error: parentOptionsError,
  refresh: refreshParentOptions,
} = useAsyncData(
  'system-menus:form-parent-options',
  () => MenusService.readMenuOptions(),
  { immediate: false, default: () => [] as MenuOption[] },
)

const parentOptionsLoading = computed(() =>
  parentOptionsStatus.value === 'pending' || parentOptionsStatus.value === 'idle',
)
const parentOptionsErrorMessage = computed(() =>
  parentOptionsStatus.value === 'error'
    ? getApiErrorMessage(parentOptionsError.value) || t('system.menus.toast.parentLoadFailed')
    : '',
)

const {
  data: permissions,
  status: permissionsStatus,
  error: permissionsError,
  refresh: refreshPermissions,
} = useAsyncData(
  'system-menus:form-permissions',
  () => PermissionsService.readPermissionOptions(),
  { immediate: false, default: () => [] as PermissionOption[] },
)

const permissionsLoading = computed(() =>
  permissionsStatus.value === 'pending' || permissionsStatus.value === 'idle',
)
const permissionsErrorMessage = computed(() =>
  permissionsStatus.value === 'error'
    ? getApiErrorMessage(permissionsError.value) || t('system.menus.toast.permissionLoadFailed')
    : '',
)

const isEdit = computed(() => props.menu !== null)
const canSave = computed(() =>
  isEdit.value ? can('system:menu:update') : can('system:menu:create'),
)

const typeItems = computed<{ label: string, value: MenuTypeValue }[]>(() => [
  { label: t('system.menus.type.dir'), value: 'dir' },
  { label: t('system.menus.type.tab'), value: 'tab' },
  { label: t('system.menus.type.iframe'), value: 'iframe' },
  { label: t('system.menus.type.link'), value: 'link' },
])

const schema = computed(() => z.object({
  parent_id: z.string().nullable(),
  title: z.string()
    .refine(value => value.trim().length > 0, t('system.menus.form.titleRequired'))
    .refine(value => value.trim().length <= 100, t('system.menus.form.titleMax')),
  code: z.string()
    .refine(value => value.trim().length > 0, t('system.menus.form.codeRequired'))
    .refine(value => value.trim().length <= 100, t('system.menus.form.codeMax')),
  menu_item_type: z.enum(['dir', 'tab', 'iframe', 'link']),
  path: z.string(),
  component: z.string(),
  url: z.string(),
  icon: z.string().nullable(),
  visibility_permission_id: z.string().nullable(),
  remark: z.string(),
  weight: z.number({ error: t('system.menus.form.weightInteger') }).int(t('system.menus.form.weightInteger')),
  cache: z.boolean(),
  status: z.boolean(),
}).superRefine((data, ctx) => {
  if (data.menu_item_type === 'tab' || data.menu_item_type === 'iframe') {
    if (!data.path.trim()) {
      ctx.addIssue({
        code: 'custom',
        path: ['path'],
        message: t('system.menus.form.pathRequired'),
      })
    }
  }
  if (data.menu_item_type === 'iframe' || data.menu_item_type === 'link') {
    if (!data.url.trim()) {
      ctx.addIssue({
        code: 'custom',
        path: ['url'],
        message: t('system.menus.form.urlRequired'),
      })
    }
    else if (!z.url().safeParse(data.url.trim()).success) {
      ctx.addIssue({
        code: 'custom',
        path: ['url'],
        message: t('system.menus.form.urlInvalid'),
      })
    }
  }
}))

function isDescendantOf(
  option: MenuOption,
  ancestorId: string,
  byId: Map<string, MenuOption>,
): boolean {
  let cursor = option.parent_id ?? null
  while (cursor) {
    if (cursor === ancestorId) return true
    cursor = byId.get(cursor)?.parent_id ?? null
  }
  return false
}

// 已加载候选 + 当前值合并去重：加载失败时不清空已有 ID，回显用已加载标题或页面传入的兜底标题。
function mergeCurrentOption(
  loaded: { id: string, title: string, code?: string }[],
  currentId: string | null | undefined,
  fallbackLabel: string | undefined,
): SelectOption[] {
  const merged = new Map<string, SelectOption>()
  if (currentId) {
    merged.set(currentId, {
      id: currentId,
      label: loaded.find(option => option.id === currentId)?.title || fallbackLabel || currentId,
      code: '',
    })
  }
  for (const option of loaded) {
    merged.set(option.id, { id: option.id, label: option.title, code: option.code ?? '' })
  }
  return [...merged.values()]
}

// 编辑时排除自身与后代，防止选到非法父级。
const parentOptions = computed<SelectOption[]>(() => {
  const editing = props.menu
  const byId = new Map(menuOptions.value.map(option => [option.id, option]))
  const candidates = editing
    ? menuOptions.value.filter(option =>
        option.id !== editing.id && !isDescendantOf(option, editing.id, byId))
    : menuOptions.value
  return mergeCurrentOption(
    candidates.map(option => ({ id: option.id, title: option.title, code: option.code })),
    editing?.parent_id,
    props.parentTitle,
  )
})

const permissionOptions = computed<SelectOption[]>(() =>
  mergeCurrentOption(
    permissions.value.map(option => ({ id: option.id, title: option.title, code: option.code })),
    props.menu?.visibility_permission_id,
    props.visibilityPermissionLabel,
  ),
)

const open = computed({
  get: () => props.open,
  set: (value: boolean) => emit('update:open', value),
})

const modalTitle = computed(() =>
  isEdit.value ? t('system.menus.form.editTitle') : t('system.menus.form.addTitle'),
)

function resetState() {
  const menu = props.menu
  state.parent_id = menu?.parent_id ?? null
  state.title = menu?.title ?? ''
  state.code = menu?.code ?? ''
  state.menu_item_type = menu?.menu_item_type ?? 'dir'
  state.path = menu?.path ?? ''
  // 逻辑组件名等于 code 表示服务端自动填充，表单留空以跟随 code 变化。
  state.component = menu?.menu_item_type === 'tab' && menu.component && menu.component !== menu.code
    ? menu.component
    : ''
  state.url = menu?.url ?? ''
  state.icon = menu?.icon ?? null
  state.visibility_permission_id = menu?.visibility_permission_id ?? null
  state.remark = menu?.remark ?? ''
  state.weight = menu?.weight ?? 0
  state.cache = menu?.cache ?? false
  state.status = menu?.status ?? true
}

watch(() => props.open, async (isOpen) => {
  if (!isOpen) return
  resetState()
  await nextTick()
  formRef.value?.clear()
  void refreshParentOptions()
  void refreshPermissions()
})

async function onSubmit(event: FormSubmitEvent<MenuFormState>) {
  if (submitting.value || !canSave.value) return
  submitting.value = true
  const data = event.data
  const menuType = data.menu_item_type === 'dir' ? null : data.menu_item_type
  const path = menuType === 'link' ? null : data.path.trim() || null
  const url = menuType === 'iframe' || menuType === 'link' ? data.url.trim() || null : null
  const component = menuType === 'tab' ? data.component.trim() || null : null
  const common = {
    parent_id: data.parent_id ?? null,
    title: data.title.trim(),
    code: data.code.trim(),
    path,
    icon: data.icon || null,
    menu_item_type: menuType,
    url,
    component,
    remark: data.remark.trim() || null,
    cache: data.cache,
    weight: data.weight,
    status: data.status,
    visibility_permission_id: data.visibility_permission_id ?? null,
  }
  const editing = props.menu
  try {
    if (editing) {
      const body: MenuUpdate = common
      await MenusService.updateMenu({ path: { id: editing.id }, body })
    }
    else {
      const body: MenuCreate = common
      await MenusService.createMenu({ body })
    }
    toast.add({
      title: t(editing ? 'system.menus.toast.updated' : 'system.menus.toast.created'),
      color: 'success',
      icon: 'i-lucide-circle-check',
    })
    emit('saved')
    open.value = false
  }
  catch (error) {
    const message = getApiErrorMessage(error)
    toast.add({
      title: t('system.menus.toast.saveFailed', { message }),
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
          :label="t('system.menus.form.parent')"
          name="parent_id"
        >
          <USelectMenu
            v-model="state.parent_id"
            :items="parentOptions"
            clear
            value-key="id"
            label-key="label"
            :filter-fields="['label', 'code']"
            :loading="parentOptionsLoading"
            :disabled="parentOptionsLoading"
            :placeholder="parentOptionsLoading
              ? t('system.menus.form.parentLoading')
              : t('system.menus.form.parentPlaceholder')"
            class="w-full"
            data-testid="menu-form-parent"
          />
          <div
            v-if="parentOptionsErrorMessage"
            class="mt-2"
          >
            <UAlert
              color="error"
              variant="subtle"
              icon="i-lucide-circle-alert"
              :title="t('system.menus.toast.parentLoadFailed')"
              :description="parentOptionsErrorMessage"
              data-testid="menu-form-parent-error"
            >
              <template #actions>
                <UButton
                  color="error"
                  variant="outline"
                  size="xs"
                  :label="t('system.menus.form.parentRetry')"
                  @click="refreshParentOptions()"
                />
              </template>
            </UAlert>
          </div>
        </UFormField>

        <UFormField
          :label="t('system.menus.form.title')"
          name="title"
          required
        >
          <UInput
            v-model="state.title"
            autocomplete="off"
            :placeholder="t('system.menus.form.titlePlaceholder')"
            class="w-full"
          />
        </UFormField>

        <UFormField
          :label="t('system.menus.form.code')"
          name="code"
          required
          :help="t('system.menus.form.codeHelp')"
        >
          <UInput
            v-model="state.code"
            autocomplete="off"
            :placeholder="t('system.menus.form.codePlaceholder')"
            class="w-full"
          />
        </UFormField>

        <UFormField
          :label="t('system.menus.form.menuItemType')"
          name="menu_item_type"
        >
          <URadioGroup
            v-model="state.menu_item_type"
            :items="typeItems"
            orientation="horizontal"
          />
        </UFormField>

        <UFormField
          v-if="state.menu_item_type !== 'link'"
          :label="t('system.menus.form.path')"
          name="path"
          :required="state.menu_item_type === 'tab' || state.menu_item_type === 'iframe'"
        >
          <UInput
            v-model="state.path"
            autocomplete="off"
            :placeholder="t('system.menus.form.pathPlaceholder')"
            class="w-full"
          />
        </UFormField>

        <UFormField
          v-if="state.menu_item_type === 'tab'"
          :label="t('system.menus.form.component')"
          name="component"
          :help="t('system.menus.form.componentHelp')"
        >
          <UInput
            v-model="state.component"
            autocomplete="off"
            :placeholder="state.code || t('system.menus.form.componentPlaceholder')"
            class="w-full"
          />
        </UFormField>

        <UFormField
          v-if="state.menu_item_type === 'iframe' || state.menu_item_type === 'link'"
          :label="t('system.menus.form.url')"
          name="url"
          required
        >
          <UInput
            v-model="state.url"
            autocomplete="off"
            :placeholder="t('system.menus.form.urlPlaceholder')"
            class="w-full"
          />
        </UFormField>

        <UFormField
          :label="t('system.menus.form.icon')"
          name="icon"
        >
          <USelectMenu
            v-model="state.icon"
            :items="LUCIDE_ICON_OPTIONS"
            virtualize
            clear
            value-key="value"
            label-key="label"
            :filter-fields="['label']"
            :search-input="{ placeholder: t('system.menus.form.iconSearchPlaceholder') }"
            :placeholder="t('system.menus.form.iconPlaceholder')"
            class="w-full"
            data-testid="menu-form-icon"
          />
        </UFormField>

        <UFormField
          :label="t('system.menus.form.visibilityPermission')"
          name="visibility_permission_id"
          :help="t('system.menus.form.visibilityPermissionHelp')"
        >
          <USelectMenu
            v-model="state.visibility_permission_id"
            :items="permissionOptions"
            clear
            value-key="id"
            label-key="label"
            :filter-fields="['label', 'code']"
            :loading="permissionsLoading"
            :disabled="permissionsLoading"
            :placeholder="permissionsLoading
              ? t('system.menus.form.visibilityPermissionLoading')
              : t('system.menus.form.visibilityPermissionPlaceholder')"
            class="w-full"
            data-testid="menu-form-visibility"
          />
          <div
            v-if="permissionsErrorMessage"
            class="mt-2"
          >
            <UAlert
              color="error"
              variant="subtle"
              icon="i-lucide-circle-alert"
              :title="t('system.menus.toast.permissionLoadFailed')"
              :description="permissionsErrorMessage"
              data-testid="menu-form-visibility-error"
            >
              <template #actions>
                <UButton
                  color="error"
                  variant="outline"
                  size="xs"
                  :label="t('system.menus.form.visibilityPermissionRetry')"
                  @click="refreshPermissions()"
                />
              </template>
            </UAlert>
          </div>
        </UFormField>

        <UFormField
          :label="t('system.menus.form.remark')"
          name="remark"
        >
          <UTextarea
            v-model="state.remark"
            :placeholder="t('system.menus.form.remarkPlaceholder')"
            :rows="2"
            class="w-full"
          />
        </UFormField>

        <div class="flex flex-wrap items-start gap-6">
          <UFormField
            :label="t('system.menus.form.weight')"
            name="weight"
          >
            <UInputNumber
              v-model="state.weight"
              :step="1"
              class="w-32"
            />
          </UFormField>
          <UFormField
            :label="t('system.menus.form.cache')"
            name="cache"
          >
            <USwitch v-model="state.cache" />
          </UFormField>
          <UFormField
            :label="t('system.menus.form.status')"
            name="status"
          >
            <USwitch v-model="state.status" />
          </UFormField>
        </div>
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
