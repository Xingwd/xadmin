<script setup lang="ts">
import type { TableColumn } from '@nuxt/ui'
import { UBadge, UIcon } from '#components'
import {
  MenusService,
  PermissionsService,
  type MenuTreePublic,
  type PermissionOption,
} from '~/client'
import { PERMISSIONS } from '~/utils/permissions'

const { t } = useI18n()
const { hasPermission } = usePermission()

const canCreate = computed(() => hasPermission(PERMISSIONS.SYSTEM_MENU_CREATE))
const canUpdate = computed(() => hasPermission(PERMISSIONS.SYSTEM_MENU_UPDATE))
const canDelete = computed(() => hasPermission(PERMISSIONS.SYSTEM_MENU_DELETE))

const quickSearch = ref('')
const searchInput = ref('')

const {
  data: menus,
  status,
  error,
  refresh,
} = useAsyncData(
  'system-menus',
  async () => {
    const result = await MenusService.readMenus({
      query: { quick_search: quickSearch.value || null },
    })
    if (!result.response?.ok || !result.data) {
      throw result.error ?? new Error('Failed to load menus')
    }
    return result.data
  },
  {
    watch: [quickSearch],
  },
)

// 父级选择器始终基于完整菜单树，搜索过滤后的扁平结果不能作为父级来源
const fullMenus = ref<MenuTreePublic[]>([])

async function loadFullMenus() {
  try {
    const result = await MenusService.readMenus()
    if (result.response?.ok && result.data) {
      fullMenus.value = result.data.data
    }
  } catch {
    // 搜索期间完整树加载失败时退回当前过滤结果
  }
}

const permissionOptions = ref<PermissionOption[]>([])
const permissionTitleById = computed(() => {
  const map = new Map<string, string>()
  for (const option of permissionOptions.value) {
    map.set(option.id, option.title)
  }
  return map
})

async function loadPermissionOptions() {
  try {
    const result = await PermissionsService.readPermissionOptions()
    if (result.response?.ok && result.data) {
      permissionOptions.value = result.data
    }
  } catch {
    permissionOptions.value = []
  }
}

onMounted(() => {
  void loadPermissionOptions()
  void loadFullMenus()
})

const rows = computed(() => menus.value?.data ?? [])
const isLoading = computed(() => status.value === 'pending')
const hasError = computed(() => status.value === 'error')

type MenuRow = {
  id: string
  menu: MenuTreePublic
  depth: number
  hasChildren: boolean
}

const expandedIds = ref<Set<string>>(new Set())
const expandAll = ref(true)

function allRowIds(nodes: MenuTreePublic[]): string[] {
  const ids: string[] = []
  for (const node of nodes) {
    ids.push(node.id)
    if (node.children?.length) ids.push(...allRowIds(node.children))
  }
  return ids
}

function expandAllRows() {
  expandedIds.value = new Set(allRowIds(rows.value))
  expandAll.value = true
}

function collapseAllRows() {
  expandedIds.value = new Set()
  expandAll.value = false
}

watch(
  rows,
  (nodes) => {
    if (expandAll.value) {
      expandedIds.value = new Set(allRowIds(nodes))
    }
  },
  { immediate: true },
)

function toggleRowExpanded(row: MenuRow) {
  const next = new Set(expandedIds.value)
  if (next.has(row.id)) {
    next.delete(row.id)
  } else {
    next.add(row.id)
  }
  expandedIds.value = next
}

const flatRows = computed<MenuRow[]>(() => {
  const out: MenuRow[] = []
  const walk = (nodes: MenuTreePublic[], depth: number) => {
    for (const node of nodes) {
      const children = node.children ?? []
      out.push({
        id: node.id,
        menu: node,
        depth,
        hasChildren: children.length > 0,
      })
      if (children.length > 0 && expandedIds.value.has(node.id)) {
        walk(children, depth + 1)
      }
    }
  }
  walk(rows.value, 0)
  return out
})

function onSearch() {
  quickSearch.value = searchInput.value.trim()
}

function resetSearch() {
  searchInput.value = ''
  quickSearch.value = ''
}

const formOpen = ref(false)
const editingMenu = ref<MenuTreePublic | null>(null)
const defaultParentId = ref<string | null>(null)
const deleteOpen = ref(false)
const deletingMenu = ref<MenuTreePublic | null>(null)

function openCreate(parentId: string | null = null) {
  editingMenu.value = null
  defaultParentId.value = parentId
  formOpen.value = true
}

function openEdit(menu: MenuTreePublic) {
  editingMenu.value = menu
  defaultParentId.value = null
  formOpen.value = true
}

function openDelete(menu: MenuTreePublic) {
  deletingMenu.value = menu
  deleteOpen.value = true
}

async function onChanged() {
  await refresh()
  await loadPermissionOptions()
  await loadFullMenus()
  // 菜单变更后立即重新拉取 /users/me，让侧边栏与可访问路由同步更新
  await useAuthStore().fetchMe()
}

function typeLabel(menu: MenuTreePublic): string {
  return t(`menus.type.${menu.menu_item_type ?? 'dir'}`)
}

function typeColor(menu: MenuTreePublic): 'neutral' | 'primary' | 'success' | 'warning' {
  switch (menu.menu_item_type) {
    case 'tab':
      return 'primary'
    case 'iframe':
      return 'success'
    case 'link':
      return 'warning'
    default:
      return 'neutral'
  }
}

const columns = computed<TableColumn<MenuRow>[]>(() => [
  {
    id: 'title',
    header: t('menus.table.title'),
    cell: ({ row }) => {
      const menu = row.original.menu
      const isExpanded = expandedIds.value.has(row.original.id)
      return h(
        'div',
        {
          class: 'flex items-center gap-1',
          style: { paddingInlineStart: `${row.original.depth * 16}px` },
        },
        [
          row.original.hasChildren
            ? h(
                'button',
                {
                  type: 'button',
                  class:
                    'flex size-6 shrink-0 items-center justify-center rounded-md text-muted hover:bg-elevated',
                  'aria-label': t('menus.table.toggleExpand', { title: menu.title }),
                  'data-testid': `menu-expand-${menu.code}`,
                  'aria-expanded': isExpanded ? 'true' : 'false',
                  onClick: (e: MouseEvent) => {
                    e.stopPropagation()
                    toggleRowExpanded(row.original)
                  },
                },
                [
                  h(UIcon, {
                    name: isExpanded ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right',
                    class: 'size-4',
                  }),
                ],
              )
            : h('span', { class: 'inline-block size-6 shrink-0' }),
          h(
            'span',
            {
              class: 'font-medium text-highlighted',
              'data-testid': `menu-title-${menu.code}`,
            },
            menu.title,
          ),
        ],
      )
    },
  },
  {
    id: 'icon',
    accessorKey: 'icon',
    header: t('menus.table.icon'),
    cell: ({ row }) =>
      row.original.menu.icon
        ? h('span', { class: 'flex size-8 items-center justify-center text-default', 'data-testid': `menu-icon-${row.original.menu.code}` }, [
            h(UIcon, { name: row.original.menu.icon, class: 'size-4' }),
          ])
        : h('span', { class: 'text-dimmed' }, t('menus.table.noComponent')),
  },
  {
    id: 'menu_item_type',
    accessorKey: 'menu_item_type',
    header: t('menus.table.type'),
    cell: ({ row }) =>
      h(
        UBadge,
        {
          color: typeColor(row.original.menu),
          variant: 'soft',
          size: 'sm',
          'data-testid': `menu-type-${row.original.menu.code}`,
        },
        () => typeLabel(row.original.menu),
      ),
  },
  {
    id: 'component',
    accessorKey: 'component',
    header: t('menus.table.component'),
    cell: ({ row }) => {
      const component = row.original.menu.component
      return component
        ? h('code', { class: 'font-mono text-xs text-muted' }, component)
        : h('span', { class: 'text-dimmed' }, t('menus.table.noComponent'))
    },
  },
  {
    id: 'path',
    accessorKey: 'path',
    header: t('menus.table.path'),
    cell: ({ row }) => {
      const value = row.original.menu.menu_item_type === 'link' ? row.original.menu.url : row.original.menu.path
      return value
        ? h('code', { class: 'font-mono text-xs text-muted' }, value)
        : h('span', { class: 'text-dimmed' }, t('menus.table.noComponent'))
    },
  },
  {
    id: 'visibility',
    header: t('menus.table.visibility'),
    cell: ({ row }) => {
      const permissionId = row.original.menu.visibility_permission_id
      if (!permissionId) {
        return h('span', { class: 'text-dimmed' }, t('menus.table.noVisibility'))
      }
      const title = permissionTitleById.value.get(permissionId) ?? permissionId
      return h('span', { class: 'text-muted', 'data-testid': `menu-visibility-${row.original.menu.code}` }, title)
    },
  },
  {
    id: 'weight',
    accessorKey: 'weight',
    header: t('menus.table.weight'),
    cell: ({ row }) =>
      h('span', { class: 'text-muted', 'data-testid': `menu-weight-${row.original.menu.code}` }, String(row.original.menu.weight ?? 0)),
  },
  {
    id: 'status',
    accessorKey: 'status',
    header: t('menus.table.status'),
    cell: ({ row }) => {
      const enabled = Boolean(row.original.menu.status)
      return h(
        UBadge,
        {
          color: enabled ? 'success' : 'warning',
          variant: 'soft',
          size: 'sm',
          'data-testid': `menu-status-${row.original.menu.code}`,
        },
        () => t(`menus.status.${enabled ? 'enabled' : 'disabled'}`),
      )
    },
  },
  {
    id: 'actions',
    header: '',
  },
])

useSeoMeta({ title: () => `${t('shell.nav.menus')} - ${t('app.title')}` })
</script>

<template>
  <div class="flex flex-col gap-6">
    <UPageHeader
      :title="t('shell.nav.menus')"
      :description="t('menus.pageDescription')"
      class="border-b-0 py-0"
      :ui="{ wrapper: 'flex-col sm:flex-row sm:items-center sm:justify-between' }"
    >
      <template #links>
        <div class="flex flex-wrap items-center gap-2">
          <UInput
            v-model="searchInput"
            data-testid="menu-search-input"
            icon="i-lucide-search"
            :placeholder="t('menus.searchPlaceholder')"
            class="w-56"
            @keyup.enter="onSearch"
          />
          <UButton
            color="neutral"
            variant="outline"
            icon="i-lucide-search"
            :label="t('menus.search')"
            data-testid="menu-search-button"
            @click="onSearch"
          />
          <UButton
            v-if="quickSearch"
            color="neutral"
            variant="ghost"
            icon="i-lucide-x"
            :label="t('menus.reset')"
            data-testid="menu-reset-button"
            @click="resetSearch"
          />
          <UButton
            color="neutral"
            variant="outline"
            :icon="expandAll ? 'i-lucide-chevrons-up' : 'i-lucide-chevrons-down'"
            :label="expandAll ? t('menus.collapseAll') : t('menus.expandAll')"
            data-testid="menu-toggle-expand-button"
            @click="expandAll ? collapseAllRows() : expandAllRows()"
          />
          <UButton
            color="neutral"
            variant="outline"
            icon="i-lucide-refresh-ccw"
            :label="t('menus.refresh')"
            :loading="isLoading"
            @click="refresh()"
          />
          <UButton
            v-if="canCreate"
            icon="i-lucide-plus"
            :label="t('menus.add')"
            data-testid="menu-add-button"
            @click="openCreate()"
          />
        </div>
      </template>
    </UPageHeader>

    <div v-if="isLoading" data-testid="menus-loading" class="space-y-3">
      <USkeleton class="h-10 w-full" />
      <USkeleton v-for="n in 5" :key="n" class="h-12 w-full" />
    </div>

    <UCard v-else-if="hasError" data-testid="menus-error">
      <UEmpty
        icon="i-lucide-circle-alert"
        :title="t('menus.loadError')"
        :description="error?.message ?? t('menus.errors.operationFailed')"
      >
        <template #actions>
          <UButton :label="t('menus.retry')" icon="i-lucide-refresh-ccw" @click="refresh()" />
        </template>
      </UEmpty>
    </UCard>

    <UCard v-else-if="rows.length === 0">
      <UEmpty
        icon="i-lucide-list-tree"
        :title="t('menus.table.noMenus')"
        :description="t('menus.table.noMenusDescription')"
      />
    </UCard>

    <template v-else>
      <UCard :ui="{ body: 'p-0 sm:p-0' }">
        <UTable
          :data="flatRows"
          :columns="columns"
          row-key="id"
          data-testid="menus-table"
        >
          <template #actions-cell="{ row }">
            <div class="flex justify-end">
              <UDropdownMenu
                v-if="canUpdate || canDelete"
                :items="[
                  [
                    ...(canCreate && !row.original.menu.menu_item_type
                      ? [
                          {
                            label: t('menus.add'),
                            icon: 'i-lucide-plus',
                            onSelect: () => openCreate(row.original.menu.id),
                          },
                        ]
                      : []),
                    ...(canUpdate
                      ? [
                          {
                            label: t('menus.actions.edit'),
                            icon: 'i-lucide-pencil',
                            onSelect: () => openEdit(row.original.menu),
                          },
                        ]
                      : []),
                    ...(canDelete
                      ? [
                          {
                            label: t('menus.actions.delete'),
                            icon: 'i-lucide-trash-2',
                            color: 'error' as const,
                            onSelect: () => openDelete(row.original.menu),
                          },
                        ]
                      : []),
                  ],
                ]"
                :content="{ align: 'end' }"
              >
                <UButton
                  color="neutral"
                  variant="ghost"
                  icon="i-lucide-ellipsis-vertical"
                  :aria-label="t('menus.actions.label')"
                  :data-testid="`menu-actions-${row.original.menu.code}`"
                />
              </UDropdownMenu>
            </div>
          </template>
        </UTable>
      </UCard>

      <div class="text-sm text-muted" data-testid="menus-total">
        {{ t('menus.table.total', { count: allRowIds(rows).length }) }}
      </div>
    </template>

    <MenusMenuFormModal
      v-model:open="formOpen"
      :menu="editingMenu"
      :tree="fullMenus.length ? fullMenus : rows"
      :default-parent-id="defaultParentId"
      @saved="onChanged"
    />
    <MenusMenuDeleteModal
      v-model:open="deleteOpen"
      :menu="deletingMenu"
      @deleted="onChanged"
    />
  </div>
</template>
