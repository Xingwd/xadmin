<script setup lang="ts">
import type { TreeItem } from '@nuxt/ui'
import type { PermissionOption } from '~/client'

type PermissionGroup = {
  key: string
  label: string
  children: PermissionLeaf[]
}

type PermissionLeaf = {
  key: string
  label: string
  permissionId: string
  code: string
}

type PermissionTreeNode = TreeItem & {
  key: string
  label: string
  permissionId?: string
  code?: string
  children?: PermissionTreeNode[]
}

const props = defineProps<{
  permissions: PermissionOption[]
  modelValue: string[]
  loading?: boolean
  error?: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string[]]
  retry: []
}>()

const { t } = useI18n()

/**
 * Group permissions by their display menu (or "ungrouped") and map them to
 * UTree items. Group nodes are presentation-only and never submitted.
 */
const treeItems = computed<PermissionTreeNode[]>(() => {
  const groups = new Map<string, PermissionGroup>()
  for (const permission of props.permissions) {
    const groupLabel = permission.menu_title || t('roles.permissionTree.ungrouped')
    const key = permission.menu_id ?? `ungrouped:${groupLabel}`
    if (!groups.has(key)) {
      groups.set(key, { key: `group:${key}`, label: groupLabel, children: [] })
    }
    groups.get(key)!.children.push({
      key: `permission:${permission.id}`,
      label: permission.title,
      permissionId: permission.id,
      code: permission.code,
    })
  }
  return Array.from(groups.values()).map((group) => ({
    key: group.key,
    label: group.label,
    children: group.children.map((leaf) => ({
      key: leaf.key,
      label: leaf.label,
      permissionId: leaf.permissionId,
      code: leaf.code,
    })),
  }))
})

const leafIdsByGroup = computed(() => {
  const map = new Map<string, string[]>()
  for (const group of treeItems.value) {
    map.set(
      group.key,
      (group.children ?? [])
        .map((child) => child.permissionId)
        .filter((id): id is string => Boolean(id)),
    )
  }
  return map
})

const selectedKeys = computed(() => props.modelValue.map((id) => `permission:${id}`))

function getTreeKey(item: PermissionTreeNode | string): string {
  return typeof item === 'string' ? item : item.key
}

function togglePermission(id: string, checked: boolean) {
  const next = new Set(props.modelValue)
  if (checked) {
    next.add(id)
  } else {
    next.delete(id)
  }
  emit('update:modelValue', Array.from(next))
}

function toggleGroup(groupKey: string, checked: boolean) {
  const ids = leafIdsByGroup.value.get(groupKey) ?? []
  const next = new Set(props.modelValue)
  for (const id of ids) {
    if (checked) {
      next.add(id)
    } else {
      next.delete(id)
    }
  }
  emit('update:modelValue', Array.from(next))
}

function groupCheckboxValue(group: PermissionTreeNode): boolean | 'indeterminate' {
  const ids = leafIdsByGroup.value.get(group.key) ?? []
  const checkedCount = ids.filter((id) => props.modelValue.includes(id)).length
  if (checkedCount === 0) return false
  if (checkedCount === ids.length) return true
  return 'indeterminate'
}

const expanded = ref<string[]>(treeItems.value.map((item) => item.key))

watch(
  treeItems,
  (items) => {
    expanded.value = items.map((item) => item.key)
  },
  { immediate: true },
)
</script>

<template>
  <div class="flex flex-col gap-2" data-testid="permission-tree">
    <div v-if="loading" class="flex items-center gap-2 py-2 text-sm text-muted">
      <UIcon name="i-lucide-loader-circle" class="size-4 animate-spin" />
      <span>{{ t('roles.permissionTree.loading') }}</span>
    </div>

    <div
      v-else-if="error"
      class="flex items-center justify-between gap-2 rounded-md border border-error/40 bg-error/5 px-3 py-2 text-sm text-error"
      data-testid="permission-tree-error"
    >
      <span>{{ t('roles.permissionTree.catalogError') }}</span>
      <UButton
        size="xs"
        color="error"
        variant="outline"
        icon="i-lucide-refresh-ccw"
        :label="t('roles.permissionTree.retry')"
        @click="emit('retry')"
      />
    </div>

    <div v-else class="max-h-80 overflow-y-auto rounded-md border border-default p-2">
      <UTree
        :items="treeItems"
        :model-value="selectedKeys as unknown as PermissionTreeNode[]"
        :expanded="expanded"
        :as="{ root: 'ul', link: 'div' }"
        multiple
        :get-key="getTreeKey"
        :label-key="'label'"
        @update:expanded="(value: string[]) => (expanded = value)"
      >
        <template #item-leading="{ item, expanded: isExpanded, handleToggle }">
          <template v-if="item.children?.length">
            <UCheckbox
              :model-value="groupCheckboxValue(item as PermissionTreeNode)"
              :aria-label="item.label"
              :data-testid="`permission-group-${item.key}`"
              @update:model-value="(value) => toggleGroup((item as PermissionTreeNode).key, value === true)"
              @click.stop
            />
            <UButton
              color="neutral"
              variant="ghost"
              size="xs"
              :icon="isExpanded ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'"
              :aria-label="item.label"
              @click.stop="handleToggle()"
            />
          </template>
          <UCheckbox
            v-else
            :model-value="modelValue.includes((item as PermissionTreeNode).permissionId ?? '')"
            :aria-label="item.label"
            :data-testid="`permission-${(item as PermissionTreeNode).code}`"
            @update:model-value="(value) => togglePermission((item as PermissionTreeNode).permissionId ?? '', value === true)"
            @click.stop
          />
        </template>
        <template #item-label="{ item }">
          <span class="flex items-center gap-2">
            <span>{{ item.label }}</span>
            <code v-if="(item as PermissionTreeNode).code" class="text-xs text-muted">
              {{ (item as PermissionTreeNode).code }}
            </code>
          </span>
        </template>
      </UTree>
    </div>
  </div>
</template>
