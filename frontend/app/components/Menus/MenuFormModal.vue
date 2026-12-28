<script setup lang="ts">
import { z } from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import {
  MenusService,
  PermissionsService,
  type MenuCreate,
  type MenuItemType,
  type MenuTreePublic,
  type MenuUpdate,
  type PermissionOption,
} from '~/client'
import { getApiErrorDetail } from '~/utils/api-error'

const props = defineProps<{
  menu: MenuTreePublic | null
  tree: MenuTreePublic[]
  defaultParentId?: string | null
}>()

const open = defineModel<boolean>('open', { required: true })

const emit = defineEmits<{
  saved: []
}>()

const { t } = useI18n()
const toast = useToast()

const isEditing = computed(() => props.menu !== null)
const saving = ref(false)

const permissionLoading = ref(false)
const permissionError = ref(false)
const permissionOptions = ref<PermissionOption[]>([])
const permissionLoaded = ref(false)

// reka-ui Select 保留空字符串作为清除值，所有用户可见用哨兵值表示
const ALL_USERS = '__all__'
const NO_PARENT = '__none__'

type ItemType = 'dir' | MenuItemType

const schema = computed(() =>
  z
    .object({
      title: z.string().trim().min(1, { message: t('menus.validation.titleRequired') }),
      code: z.string().trim().min(1, { message: t('menus.validation.codeRequired') }),
      itemType: z.enum(['dir', 'tab', 'iframe', 'link']),
      path: z.string().trim().optional(),
      component: z.string().trim().optional(),
      url: z.string().trim().optional(),
      icon: z
        .string()
        .nullable()
        .optional()
        .refine((value) => !value || value.startsWith('i-lucide-'), {
          message: t('menus.validation.iconInvalid'),
        }),
      visibilityPermissionId: z.string(),
      remark: z.string().optional(),
      weight: z.number().int(),
      cache: z.boolean(),
      status: z.boolean(),
    })
    .superRefine((data, ctx) => {
      if (data.itemType === 'iframe' || data.itemType === 'link') {
        if (!data.url) {
          ctx.addIssue({
            code: 'custom',
            path: ['url'],
            message: t('menus.validation.urlRequired'),
          })
        } else if (!/^(https?:\/\/|\/)/i.test(data.url)) {
          ctx.addIssue({
            code: 'custom',
            path: ['url'],
            message: t('menus.validation.urlInvalid'),
          })
        }
      }
    }),
)

type FormState = {
  parentId: string
  title: string
  code: string
  itemType: ItemType
  path: string
  component: string
  url: string
  icon: string | null
  visibilityPermissionId: string
  remark: string
  weight: number
  cache: boolean
  status: boolean
}

const state = reactive<FormState>({
  parentId: NO_PARENT,
  title: '',
  code: '',
  itemType: 'dir',
  path: '',
  component: '',
  url: '',
  icon: null,
  visibilityPermissionId: ALL_USERS,
  remark: '',
  weight: 0,
  cache: false,
  status: true,
})

const itemTypeItems = computed(() => [
  { label: t('menus.type.dir'), value: 'dir' },
  { label: t('menus.type.tab'), value: 'tab' },
  { label: t('menus.type.iframe'), value: 'iframe' },
  { label: t('menus.type.link'), value: 'link' },
])

const permissionItems = computed(() => [
  { label: t('menus.fields.visibilityPlaceholder'), value: ALL_USERS },
  ...permissionOptions.value.map((item) => ({
    label: `${item.title} (${item.code})`,
    value: item.id,
  })),
])

const DEFAULT_COMPONENT = computed(() => state.code.trim())

const excludedParentIds = computed(() => {
  if (!props.menu) return new Set<string>()
  return subtreeMenuIds(props.tree, props.menu.id)
})

const isExternal = computed(
  () => state.itemType === 'iframe' || state.itemType === 'link',
)

async function loadPermissions() {
  permissionLoading.value = true
  permissionError.value = false
  try {
    const result = await PermissionsService.readPermissionOptions()
    if (!result.response?.ok || !result.data) {
      throw result.error ?? new Error('Failed to load permission options')
    }
    permissionOptions.value = result.data
    permissionLoaded.value = true
  } catch {
    permissionError.value = true
    permissionLoaded.value = false
    permissionOptions.value = []
  } finally {
    permissionLoading.value = false
  }
}

function resetForm() {
  const menu = props.menu
  state.parentId = menu?.parent_id ?? props.defaultParentId ?? NO_PARENT
  state.title = menu?.title ?? ''
  state.code = menu?.code ?? ''
  state.itemType = menu?.menu_item_type ?? 'dir'
  state.path = menu?.path ?? ''
  // 逻辑组件名等于 code 时视为默认值，留空让后端按 code 推导并在改 code 时保持同步
  state.component =
    menu?.component && menu.component !== menu.code ? menu.component : ''
  state.url = menu?.url ?? ''
  state.icon = menu?.icon ?? null
  state.visibilityPermissionId = menu?.visibility_permission_id ?? ALL_USERS
  state.remark = menu?.remark ?? ''
  state.weight = menu?.weight ?? 0
  state.cache = menu?.cache ?? false
  state.status = menu?.status ?? true
}

watch(
  open,
  (isOpen) => {
    if (!isOpen) return
    resetForm()
    permissionLoaded.value = false
    permissionError.value = false
    void loadPermissions()
  },
  { immediate: true },
)

function buildBody(data: FormState): MenuCreate {
  const itemType = data.itemType
  return {
    parent_id: data.parentId === NO_PARENT ? null : data.parentId,
    code: data.code,
    title: data.title,
    menu_item_type: itemType === 'dir' ? null : itemType,
    path: itemType === 'tab' || itemType === 'iframe' ? data.path || null : null,
    component: itemType === 'tab' ? data.component || null : null,
    url: itemType === 'iframe' || itemType === 'link' ? data.url || null : null,
    icon: data.icon || null,
    remark: data.remark || null,
    visibility_permission_id:
      data.visibilityPermissionId === ALL_USERS
        ? null
        : data.visibilityPermissionId,
    weight: data.weight,
    cache: data.cache,
    status: data.status,
  }
}

async function onSubmit(_event: FormSubmitEvent<z.output<typeof schema.value>>) {
  if (saving.value) return
  saving.value = true
  try {
    const body = buildBody(state)
    if (props.menu) {
      const update: MenuUpdate = { ...body }
      // 权限选项加载失败时省略 visibility_permission_id，保留原设置
      if (permissionError.value && !permissionLoaded.value) {
        delete update.visibility_permission_id
      }
      await unwrapRequest(
        MenusService.updateMenu({ path: { id: props.menu.id }, body: update }),
        t('menus.errors.operationFailed'),
      )
      toast.add({ title: t('menus.messages.updated'), color: 'success' })
    } else {
      await unwrapRequest(
        MenusService.createMenu({ body }),
        t('menus.errors.operationFailed'),
      )
      toast.add({ title: t('menus.messages.created'), color: 'success' })
    }
    open.value = false
    emit('saved')
  } catch (error) {
    toast.add({
      title: getApiErrorDetail(error) ?? t('menus.errors.operationFailed'),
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
    :title="isEditing ? t('menus.edit.title') : t('menus.create.title')"
    :description="isEditing ? t('menus.edit.description') : t('menus.create.description')"
    :dismissible="!saving"
    :ui="{ content: 'sm:max-w-2xl' }"
  >
    <template #body>
      <UForm :schema="schema" :state="state" class="flex flex-col gap-4" @submit="onSubmit">
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField :label="t('menus.fields.parent')" name="parentId">
            <MenusParentPicker
              :menus="tree"
              :exclude-ids="excludedParentIds"
              :model-value="state.parentId === NO_PARENT ? null : state.parentId"
              @update:model-value="(value) => (state.parentId = value ?? NO_PARENT)"
            />
          </UFormField>

          <UFormField :label="t('menus.fields.itemType')" name="itemType">
            <USelect
              v-model="state.itemType"
              :items="itemTypeItems"
              value-key="value"
              data-testid="menu-type-select"
              class="w-full"
            />
          </UFormField>
        </div>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField :label="t('menus.fields.title')" name="title" required>
            <UInput
              v-model="state.title"
              data-testid="menu-title-input"
              :placeholder="t('menus.fields.title')"
              class="w-full"
            />
          </UFormField>

          <UFormField
            :label="t('menus.fields.code')"
            name="code"
            :help="t('menus.fields.codeHelp')"
            required
          >
            <UInput
              v-model="state.code"
              data-testid="menu-code-input"
              :placeholder="t('menus.fields.code')"
              class="w-full"
            />
          </UFormField>
        </div>

        <div v-if="state.itemType !== 'link'" class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField
            :label="t('menus.fields.path')"
            name="path"
            :help="t('menus.fields.pathHelp')"
          >
            <UInput
              v-model="state.path"
              data-testid="menu-path-input"
              :placeholder="t('menus.fields.pathHelp')"
              class="w-full"
            />
          </UFormField>

          <UFormField
            v-if="state.itemType === 'tab'"
            :label="t('menus.fields.component')"
            name="component"
            :help="t('menus.fields.componentHelp')"
          >
            <UInput
              v-model="state.component"
              data-testid="menu-component-input"
              :placeholder="DEFAULT_COMPONENT"
              class="w-full"
            />
          </UFormField>
        </div>

        <UFormField
          v-if="isExternal"
          :label="t('menus.fields.url')"
          name="url"
          required
        >
          <UInput
            v-model="state.url"
            data-testid="menu-url-input"
            :placeholder="t('menus.fields.url')"
            class="w-full"
          />
        </UFormField>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField :label="t('menus.fields.icon')" name="icon">
            <MenusIconPicker v-model="state.icon" />
          </UFormField>

          <UFormField
            :label="t('menus.fields.visibility')"
            name="visibilityPermissionId"
            :help="permissionError ? t('menus.errors.permissionOptionsFailed') : t('menus.fields.visibilityHelp')"
          >
            <USelect
              v-model="state.visibilityPermissionId"
              :items="permissionItems"
              value-key="value"
              :loading="permissionLoading"
              :disabled="permissionLoading || permissionError"
              data-testid="menu-visibility-select"
              class="w-full"
            />
          </UFormField>
        </div>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField :label="t('menus.fields.weight')" name="weight">
            <UInputNumber
              v-model="state.weight"
              data-testid="menu-weight-input"
              class="w-full"
            />
          </UFormField>

          <UFormField :label="t('menus.fields.status')" name="status">
            <USwitch
              v-model="state.status"
              data-testid="menu-status-switch"
              :label="state.status ? t('menus.status.enabled') : t('menus.status.disabled')"
            />
          </UFormField>
        </div>

        <UFormField :label="t('menus.fields.remark')" name="remark">
          <UTextarea
            v-model="state.remark"
            data-testid="menu-remark-input"
            :rows="2"
            class="w-full"
          />
        </UFormField>

        <UFormField :label="t('menus.fields.cache')" name="cache">
          <USwitch v-model="state.cache" data-testid="menu-cache-switch" />
        </UFormField>

        <div class="flex justify-end gap-2">
          <UButton
            color="neutral"
            variant="outline"
            :disabled="saving"
            :label="t('menus.actions.cancel')"
            @click="open = false"
          />
          <UButton
            type="submit"
            :loading="saving"
            :disabled="permissionLoading"
            :label="t('menus.actions.save')"
            data-testid="menu-save-button"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>
