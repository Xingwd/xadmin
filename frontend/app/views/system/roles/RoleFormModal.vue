<script setup lang="ts">
import type { FormSubmitEvent } from '@nuxt/ui'
import { z } from 'zod'
import type { PermissionOption, RoleCreate, RolePublic, RoleStatus, RoleUpdate } from '~/client'
import { PermissionsService, RolesService } from '~/client'
import { getApiErrorMessage } from '~/utils/session'

interface PermissionLeafNode {
  kind: 'permission'
  id: string
  permissionId: string
  label: string
  code: string
}

interface PermissionGroupNode {
  kind: 'group'
  id: string
  label: string
  defaultExpanded: boolean
  children: PermissionLeafNode[]
}

type PermissionNode = PermissionGroupNode | PermissionLeafNode

interface RoleFormState {
  name: string
  code: string
  description: string
  status: RoleStatus
  sort: number
}

function isPermissionNode(node: PermissionNode): node is PermissionLeafNode {
  return node.kind === 'permission'
}

function isGroupNode(node: PermissionNode): node is PermissionGroupNode {
  return node.kind === 'group'
}

const props = defineProps<{
  open: boolean
  role: RolePublic | null
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  'saved': []
}>()

const { t } = useI18n()
const toast = useToast()
const { can } = usePermission()

const formRef = useTemplateRef('formRef')
const formId = 'role-form'

const state = reactive<RoleFormState>({
  name: '',
  code: '',
  description: '',
  status: 'enabled',
  sort: 0,
})

const submitting = ref(false)

// #44：权限目录三态守卫。只有 success 才渲染/提交权限树；error 显示 UAlert + 重试并跳过权限替换；
// pending/idle 禁用保存。 checkedIds 独立于目录数据保存，目录失败时不会清空已有选择。
const {
  data: permissionOptions,
  status: permissionsStatus,
  error: permissionsError,
  refresh: refreshPermissions,
} = useAsyncData(
  'system-roles:form-permissions',
  () => PermissionsService.readPermissionOptions(),
  { immediate: false, default: () => [] as PermissionOption[] },
)

const permissionsPending = computed(() =>
  permissionsStatus.value === 'pending' || permissionsStatus.value === 'idle',
)
const permissionsReady = computed(() => permissionsStatus.value === 'success')
const permissionsErrorMessage = computed(() =>
  permissionsStatus.value === 'error'
    ? getApiErrorMessage(permissionsError.value) || t('system.roles.toast.permissionsLoadFailed')
    : '',
)

const isEdit = computed(() => props.role !== null)
const canSave = computed(() =>
  isEdit.value ? can('system:role:update') : can('system:role:create'),
)
const saveDisabled = computed(() => submitting.value || permissionsPending.value)

const statusItems = computed<{ label: string, value: RoleStatus }[]>(() => [
  { label: t('system.roles.enabled'), value: 'enabled' },
  { label: t('system.roles.disabled'), value: 'disabled' },
])

const schema = computed(() => z.object({
  name: z.string().refine(value => value.trim().length > 0, t('system.roles.form.nameRequired')),
  code: z.string().refine(value => value.trim().length > 0, t('system.roles.form.codeRequired')),
  description: z.string(),
  status: z.enum(['enabled', 'disabled']),
  sort: z.number({ error: t('system.roles.form.sortInteger') }).int(t('system.roles.form.sortInteger')),
}))

const permissionTree = computed<PermissionNode[]>(() => {
  const groups = new Map<string, PermissionGroupNode>()
  for (const option of permissionOptions.value) {
    const groupTitle = option.menu_title || t('common.ungrouped')
    if (!groups.has(groupTitle)) {
      groups.set(groupTitle, {
        kind: 'group',
        id: `group:${groupTitle}`,
        label: groupTitle,
        defaultExpanded: true,
        children: [],
      })
    }
    groups.get(groupTitle)!.children.push({
      kind: 'permission',
      id: option.id,
      permissionId: option.id,
      label: option.title,
      code: option.code,
    })
  }
  return [...groups.values()]
})

// 当前勾选的权限 id 是授权状态的唯一来源；组节点不进入 checkedIds。
const checkedIds = ref<string[]>([])
const selectedNodes = ref<PermissionNode[]>([])
const catalogReady = ref(false)

function syncSelectionFromChecked() {
  const nodes: PermissionNode[] = []
  for (const group of permissionTree.value) {
    if (!isGroupNode(group)) continue
    const checkedChildren = group.children.filter(child => checkedIds.value.includes(child.permissionId))
    nodes.push(...checkedChildren)
    if (group.children.length > 0 && checkedChildren.length === group.children.length) {
      nodes.push(group)
    }
  }
  selectedNodes.value = nodes
}

watch(permissionTree, () => {
  syncSelectionFromChecked()
})

// 目录状态变化时更新就绪标志，但绝不动 checkedIds。
watch(permissionsStatus, (status) => {
  catalogReady.value = status === 'success'
  syncSelectionFromChecked()
})

function getNodeKey(node: PermissionNode): string {
  return node.id
}

function onTreeSelectionChange(nodes: PermissionNode[]) {
  selectedNodes.value = nodes
  // 目录未就绪时不覆盖已选状态（#44）。
  if (!catalogReady.value) return
  checkedIds.value = nodes
    .filter(isPermissionNode)
    .map(node => node.permissionId)
}

function onTreeSelect(event: Event) {
  const detail = (event as CustomEvent<{ originalEvent?: Event }>).detail
  if (detail?.originalEvent?.type === 'click') event.preventDefault()
}

const open = computed({
  get: () => props.open,
  set: (value: boolean) => emit('update:open', value),
})

const modalTitle = computed(() =>
  isEdit.value ? t('system.roles.form.editTitle') : t('system.roles.form.addTitle'),
)

function resetState() {
  const role = props.role
  state.name = role?.name ?? ''
  state.code = role?.code ?? ''
  state.description = role?.description ?? ''
  state.status = role?.status ?? 'enabled'
  state.sort = role?.sort ?? 0
  checkedIds.value = (role?.permissions ?? []).map(permission => permission.id)
  catalogReady.value = permissionsStatus.value === 'success'
  syncSelectionFromChecked()
}

watch(() => props.open, async (isOpen) => {
  if (!isOpen) return
  resetState()
  await nextTick()
  formRef.value?.clear()
  void refreshPermissions()
}, { immediate: true })

async function onSubmit(event: FormSubmitEvent<RoleFormState>) {
  if (submitting.value || !canSave.value || permissionsPending.value) return
  submitting.value = true
  const data = event.data
  const description = data.description.trim() || null
  const editing = props.role
  try {
    const body: RoleCreate = {
      name: data.name.trim(),
      code: data.code.trim(),
      description,
      status: data.status,
      sort: data.sort,
    }
    let roleId: string
    if (editing) {
      const updateBody: RoleUpdate = body
      const updated = await RolesService.updateRole({ path: { id: editing.id }, body: updateBody })
      roleId = updated.id
    }
    else {
      const created = await RolesService.createRole({ body })
      roleId = created.id
    }

    if (permissionsReady.value) {
      // 第二次调用失败：关闭弹窗、刷新列表并明确提示，避免重复保存撞 409。
      try {
        await RolesService.replaceRolePermissions({
          path: { id: roleId },
          body: { permission_ids: [...checkedIds.value] },
        })
      }
      catch {
        toast.add({
          title: t(editing
            ? 'system.roles.toast.updatePermissionsFailed'
            : 'system.roles.toast.createPermissionsFailed'),
          color: 'error',
          icon: 'i-lucide-circle-alert',
        })
        emit('saved')
        open.value = false
        return
      }
    }
    else {
      // 目录未就绪：只保存角色属性，跳过权限替换，绝不把空数组当「清空全部权限」提交。
      toast.add({
        title: t('system.roles.toast.permissionsSkipped'),
        color: 'warning',
        icon: 'i-lucide-triangle-alert',
      })
    }

    toast.add({
      title: t(editing ? 'system.roles.toast.updated' : 'system.roles.toast.created'),
      color: 'success',
      icon: 'i-lucide-circle-check',
    })
    emit('saved')
    open.value = false
  }
  catch (error) {
    const message = getApiErrorMessage(error)
    toast.add({
      title: t('system.roles.toast.saveFailed', { message }),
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
          :label="t('system.roles.form.name')"
          name="name"
          required
        >
          <UInput
            v-model="state.name"
            autocomplete="off"
            :placeholder="t('system.roles.form.namePlaceholder')"
            class="w-full"
          />
        </UFormField>

        <UFormField
          :label="t('system.roles.form.code')"
          name="code"
          required
        >
          <UInput
            v-model="state.code"
            autocomplete="off"
            :placeholder="t('system.roles.form.codePlaceholder')"
            class="w-full"
          />
        </UFormField>

        <UFormField
          :label="t('system.roles.form.description')"
          name="description"
        >
          <UTextarea
            v-model="state.description"
            :placeholder="t('system.roles.form.descriptionPlaceholder')"
            :rows="2"
            class="w-full"
          />
        </UFormField>

        <div class="flex flex-wrap items-start gap-6">
          <UFormField
            :label="t('system.roles.form.status')"
            name="status"
          >
            <URadioGroup
              v-model="state.status"
              :items="statusItems"
              orientation="horizontal"
            />
          </UFormField>

          <UFormField
            :label="t('system.roles.form.sort')"
            name="sort"
          >
            <UInputNumber
              v-model="state.sort"
              :step="1"
              class="w-32"
            />
          </UFormField>
        </div>

        <div class="space-y-2">
          <div class="text-sm font-medium text-default">
            {{ t('system.roles.form.permissions') }}
          </div>

          <div
            v-if="permissionsPending"
            class="flex items-center gap-2 rounded-md border border-default p-3 text-sm text-muted"
          >
            <UIcon
              name="i-lucide-loader-circle"
              class="size-4 animate-spin"
            />
            <span>{{ t('system.roles.form.permissionsLoading') }}</span>
          </div>

          <div
            v-else-if="permissionsStatus === 'error'"
            class="space-y-2"
          >
            <UAlert
              color="error"
              variant="subtle"
              icon="i-lucide-circle-alert"
              :title="t('system.roles.form.permissionsLoadFailed')"
              :description="permissionsErrorMessage"
              data-testid="role-form-permissions-error"
            >
              <template #actions>
                <UButton
                  color="error"
                  variant="outline"
                  size="xs"
                  :label="t('system.roles.form.permissionsRetry')"
                  @click="refreshPermissions()"
                />
              </template>
            </UAlert>
            <p class="text-xs text-muted">
              {{ t('system.roles.form.permissionsHint') }}
            </p>
          </div>

          <template v-else-if="permissionsReady">
            <UTree
              :model-value="selectedNodes"
              :items="permissionTree"
              :get-key="getNodeKey"
              :as="{ root: 'ul', link: 'div' }"
              multiple
              propagate-select
              bubble-select
              class="w-full rounded-md border border-default p-2"
              data-testid="role-form-permissions"
              @update:model-value="onTreeSelectionChange"
              @select="onTreeSelect"
            >
              <template #item-leading="{ item, selected: isSelected, indeterminate, handleSelect }">
                <UCheckbox
                  :model-value="indeterminate ? 'indeterminate' : isSelected"
                  :aria-label="item.label"
                  tabindex="-1"
                  @change="handleSelect"
                  @click.stop
                />
              </template>
              <template #item-label="{ item }">
                <span class="flex min-w-0 flex-col">
                  <span class="truncate">{{ item.label }}</span>
                  <span
                    v-if="isPermissionNode(item)"
                    class="truncate text-xs text-muted"
                  >{{ item.code }}</span>
                </span>
              </template>
            </UTree>
          </template>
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
          :disabled="saveDisabled"
          :label="submitting ? t('common.saving') : t('common.save')"
        />
      </div>
    </template>
  </UModal>
</template>
