<script setup lang="ts">
import type { DropdownMenuItem, TableColumn } from '@nuxt/ui'
import type { LocationQueryValue } from 'vue-router'
import type { MenuItemType, MenuOption, MenuTreePublic, PermissionOption } from '~/client'
import { MenusService, PermissionsService } from '~/client'
import { getApiErrorMessage } from '~/utils/session'
import MenuFormModal from './MenuFormModal.vue'

defineOptions({ name: 'SystemMenusView' })

const PAGE_SIZES = [10, 20, 50, 100] as const
const DEFAULT_PAGE = 1
const DEFAULT_LIMIT = 10
const DEFAULT_QUICK_SEARCH = ''

type PageSize = (typeof PAGE_SIZES)[number]

function isPageSize(value: number): value is PageSize {
  return (PAGE_SIZES as readonly number[]).includes(value)
}

interface QueryState {
  page: number
  limit: PageSize
  quick_search: string
}

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const userStore = useUserStore()
const { can } = usePermission()

const canCreate = computed(() => can('system:menu:create'))
const canUpdate = computed(() => can('system:menu:update'))
const canDelete = computed(() => can('system:menu:delete'))

// 列定义：纯数据内联在页面顶部；富交互全部走具名槽。
const columns = computed<TableColumn<MenuTreePublic>[]>(() => [
  { id: 'title', accessorKey: 'title', header: t('system.menus.columns.title'), enableSorting: false },
  { id: 'code', accessorKey: 'code', header: t('system.menus.columns.code'), enableSorting: false },
  { id: 'icon', accessorKey: 'icon', header: t('system.menus.columns.icon'), enableSorting: false },
  { id: 'menu_item_type', accessorKey: 'menu_item_type', header: t('system.menus.columns.menu_item_type'), enableSorting: false },
  { id: 'path', accessorKey: 'path', header: t('system.menus.columns.path'), enableSorting: false },
  { id: 'weight', accessorKey: 'weight', header: t('system.menus.columns.weight'), enableSorting: false },
  { id: 'visibility', header: t('system.menus.columns.visibility'), enableSorting: false },
  { id: 'status', accessorKey: 'status', header: t('system.menus.columns.status'), enableSorting: false },
  { id: 'actions', header: t('system.menus.columns.actions'), enableSorting: false, enableHiding: false },
])

function queryString(value: LocationQueryValue | LocationQueryValue[] | undefined): string | undefined {
  return typeof value === 'string' ? value : undefined
}

function readPage(value: LocationQueryValue | LocationQueryValue[] | undefined): number {
  const raw = queryString(value)
  if (!raw || !/^\d+$/.test(raw)) return DEFAULT_PAGE
  const page = Number(raw)
  return page >= 1 ? page : DEFAULT_PAGE
}

function readLimit(value: LocationQueryValue | LocationQueryValue[] | undefined): PageSize {
  const raw = queryString(value)
  const limit = raw && /^\d+$/.test(raw) ? Number(raw) : Number.NaN
  return isPageSize(limit) ? limit : DEFAULT_LIMIT
}

// route.query 是查询状态的唯一来源；非法值静默回落到默认。
const queryParams = computed<QueryState>(() => ({
  page: readPage(route.query.page),
  limit: readLimit(route.query.limit),
  quick_search: queryString(route.query.quick_search) ?? DEFAULT_QUICK_SEARCH,
}))

const apiQuery = computed(() => ({
  skip: (queryParams.value.page - 1) * queryParams.value.limit,
  limit: queryParams.value.limit,
  quick_search: queryParams.value.quick_search || undefined,
}))

function updateQuery(patch: Partial<QueryState>) {
  const next: QueryState = { ...queryParams.value, ...patch }
  const query: Record<string, string> = {}
  if (next.page !== DEFAULT_PAGE) query.page = String(next.page)
  if (next.limit !== DEFAULT_LIMIT) query.limit = String(next.limit)
  if (next.quick_search !== DEFAULT_QUICK_SEARCH) query.quick_search = next.quick_search
  void router.replace({ query })
}

const {
  data: menusPage,
  status,
  error,
  refresh,
} = useAsyncData(
  'system-menus',
  () => MenusService.readMenus({ query: apiQuery.value }),
  { watch: [() => route.query] },
)

// 展示用选项：菜单（父级标题）与权限（可见性权限标题）。
const {
  data: menuOptions,
  refresh: refreshMenuOptions,
} = useAsyncData(
  'system-menus:options',
  () => MenusService.readMenuOptions(),
  { default: () => [] as MenuOption[] },
)

const { data: permissionOptions } = useAsyncData(
  'system-menus:permissions',
  () => PermissionsService.readPermissionOptions(),
  { default: () => [] as PermissionOption[] },
)

const rows = computed<MenuTreePublic[]>(() => menusPage.value?.data ?? [])
const count = computed(() => menusPage.value?.count ?? 0)
const loading = computed(() => status.value === 'pending')
const loadError = computed(() => (status.value === 'error' ? getApiErrorMessage(error.value) : ''))

const menuTitles = computed(() => new Map(menuOptions.value.map(option => [option.id, option.title])))
const permissionTitles = computed(() =>
  new Map(permissionOptions.value.map(option => [option.id, option.title])),
)

// 树形展开状态：默认展开全部有子节点的行；查询条件变化时恢复为全部展开。
const expanded = ref<Record<string, boolean>>({})

function expandAllWithChildren(nodes: MenuTreePublic[], next: Record<string, boolean>) {
  for (const node of nodes) {
    if (node.children?.length) {
      if (!(node.id in next)) next[node.id] = true
      expandAllWithChildren(node.children, next)
    }
  }
}

watch(queryParams, () => {
  expanded.value = {}
})

watch(rows, (list) => {
  const next = { ...expanded.value }
  expandAllWithChildren(list, next)
  expanded.value = next
}, { immediate: true })

// 快速搜索：输入防抖 300ms，回车与清空立即生效。
const searchText = ref(queryParams.value.quick_search)
let searchTimer: ReturnType<typeof setTimeout> | undefined

function flushSearch() {
  if (searchTimer) {
    clearTimeout(searchTimer)
    searchTimer = undefined
  }
  if (searchText.value === queryParams.value.quick_search) return
  updateQuery({ quick_search: searchText.value, page: DEFAULT_PAGE })
}

function onSearchInput(value: string | number) {
  searchText.value = String(value)
  if (searchTimer) clearTimeout(searchTimer)
  if (searchText.value === '') {
    flushSearch()
    return
  }
  searchTimer = setTimeout(flushSearch, 300)
}

function onSearchEnter() {
  flushSearch()
}

function clearSearch() {
  searchText.value = ''
  flushSearch()
}

watch(() => queryParams.value.quick_search, (value) => {
  if (value !== searchText.value) searchText.value = value
})

onBeforeUnmount(() => {
  if (searchTimer) clearTimeout(searchTimer)
})

// 列显隐：默认全显示，不持久化。
const columnVisibility = ref<Record<string, boolean>>({})
const columnItems = computed<DropdownMenuItem[]>(() =>
  columns.value
    .filter(column => column.enableHiding !== false && column.id)
    .map(column => ({
      type: 'checkbox' as const,
      label: String(column.header ?? column.id),
      checked: columnVisibility.value[column.id!] !== false,
      onUpdateChecked: (checked: boolean) => {
        columnVisibility.value = {
          ...columnVisibility.value,
          [column.id!]: checked,
        }
      },
    })),
)

// 分页：换页或每页条数变化写回 URL；每页条数变化回到第 1 页。
function onPageChange(page: number) {
  updateQuery({ page })
}

function onLimitChange(value: number | string) {
  const limit = Number(value)
  if (!isPageSize(limit)) return
  updateQuery({ limit, page: DEFAULT_PAGE })
}

// 菜单结构改动后：刷新当前列表与菜单展示选项，并重新拉取 /users/me 让侧边栏立即按新结构呈现。
async function refreshAfterChange() {
  await Promise.all([
    refresh(),
    refreshMenuOptions(),
    // 侧边栏刷新失败不影响列表操作，列表错误态仍由 loadError 呈现。
    userStore.refreshMe().catch(() => {}),
  ])
}

// 新增 / 编辑弹窗。
const formOpen = ref(false)
const editingMenu = ref<MenuTreePublic | null>(null)
const editingParentTitle = ref('')
const editingPermissionLabel = ref('')

function openCreate() {
  editingMenu.value = null
  editingParentTitle.value = ''
  editingPermissionLabel.value = ''
  formOpen.value = true
}

function openEdit(menu: MenuTreePublic) {
  editingMenu.value = menu
  editingParentTitle.value = menu.parent_id ? (menuTitles.value.get(menu.parent_id) ?? '') : ''
  editingPermissionLabel.value = menu.visibility_permission_id
    ? (permissionTitles.value.get(menu.visibility_permission_id) ?? '')
    : ''
  formOpen.value = true
}

// 删除确认弹窗。
const deleteTarget = ref<MenuTreePublic | null>(null)
const deleting = ref(false)

const deleteModalOpen = computed({
  get: () => deleteTarget.value !== null,
  set: (value: boolean) => {
    if (!value) deleteTarget.value = null
  },
})

const deleteMessage = computed(() =>
  deleteTarget.value
    ? t('system.menus.deleteModal.single', {
        title: deleteTarget.value.title,
        code: deleteTarget.value.code,
      })
    : '',
)

function openDelete(menu: MenuTreePublic) {
  deleteTarget.value = menu
}

async function confirmDelete() {
  if (deleting.value) return
  const target = deleteTarget.value
  if (!target) return
  deleting.value = true
  try {
    await MenusService.deleteMenu({ path: { id: target.id } })
    toast.add({
      title: t('system.menus.toast.deleted'),
      color: 'success',
      icon: 'i-lucide-circle-check',
    })
  }
  catch (err) {
    toast.add({
      title: t('system.menus.toast.deleteFailed', { message: getApiErrorMessage(err) }),
      color: 'error',
      icon: 'i-lucide-circle-alert',
    })
  }
  finally {
    deleting.value = false
    deleteTarget.value = null
    await refreshAfterChange()
  }
}

type MenuTypeMeta = {
  labelKey: string
  color: 'neutral' | 'primary' | 'success' | 'warning'
}

const MENU_TYPE_META: Record<'dir' | MenuItemType, MenuTypeMeta> = {
  dir: { labelKey: 'system.menus.type.dir', color: 'neutral' },
  tab: { labelKey: 'system.menus.type.tab', color: 'primary' },
  iframe: { labelKey: 'system.menus.type.iframe', color: 'success' },
  link: { labelKey: 'system.menus.type.link', color: 'warning' },
}

function typeMeta(type: MenuItemType | null | undefined): MenuTypeMeta {
  return MENU_TYPE_META[type ?? 'dir']
}

function typeLabel(type: MenuItemType | null | undefined): string {
  return t(typeMeta(type).labelKey)
}

function typeColor(type: MenuItemType | null | undefined): MenuTypeMeta['color'] {
  return typeMeta(type).color
}

function visibilityTitle(menu: MenuTreePublic): string {
  if (!menu.visibility_permission_id) return '—'
  return permissionTitles.value.get(menu.visibility_permission_id) ?? menu.visibility_permission_id
}

function menuLink(menu: MenuTreePublic): string {
  if (menu.menu_item_type === 'iframe' || menu.menu_item_type === 'link') {
    return menu.url || '—'
  }
  return menu.path || '—'
}
</script>

<template>
  <div class="space-y-4 p-6">
    <!-- 工具栏 -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-2">
        <UButton
          icon="i-lucide-refresh-cw"
          color="neutral"
          variant="outline"
          :aria-label="t('system.menus.refresh')"
          :loading="loading"
          @click="refresh()"
        />
        <UButton
          v-if="canCreate"
          icon="i-lucide-plus"
          :label="t('system.menus.add')"
          @click="openCreate"
        />
      </div>

      <div class="flex items-center gap-2">
        <UInput
          :model-value="searchText"
          icon="i-lucide-search"
          :placeholder="t('system.menus.searchPlaceholder')"
          :aria-label="t('common.search')"
          class="w-56"
          @update:model-value="onSearchInput"
          @keydown.enter.prevent="onSearchEnter"
        >
          <template
            v-if="searchText"
            #trailing
          >
            <UButton
              icon="i-lucide-x"
              color="neutral"
              variant="ghost"
              size="xs"
              :aria-label="t('common.clear')"
              @click="clearSearch"
            />
          </template>
        </UInput>

        <UDropdownMenu :items="columnItems">
          <UButton
            icon="i-lucide-columns-3"
            color="neutral"
            variant="outline"
            :aria-label="t('system.menus.toggleColumns')"
          />
        </UDropdownMenu>
      </div>
    </div>

    <!-- 错误态 -->
    <UAlert
      v-if="loadError"
      color="error"
      icon="i-lucide-circle-alert"
      :title="t('system.menus.loadFailed')"
      :description="loadError"
    >
      <template #actions>
        <UButton
          color="error"
          variant="outline"
          size="xs"
          :label="t('common.retry')"
          @click="refresh()"
        />
      </template>
    </UAlert>

    <!-- 表格：树形行（子节点挂在 children 上） -->
    <UTable
      v-else
      v-model:expanded="expanded"
      v-model:column-visibility="columnVisibility"
      :data="rows"
      :columns="columns"
      :get-sub-rows="(row: MenuTreePublic) => row.children"
      :get-row-id="(row: MenuTreePublic) => row.id"
      :expanded-options="{ autoResetExpanded: false }"
      :loading="loading"
      :empty="t('system.menus.empty')"
      :ui="{ td: 'empty:p-0' }"
      data-testid="menus-table"
    >
      <template #title-cell="{ row }">
        <div
          class="flex items-center gap-1"
          :style="{ paddingLeft: `${row.depth * 1.25}rem` }"
          data-testid="menus-title-cell"
          :data-depth="row.depth"
          :data-code="row.original.code"
        >
          <UButton
            v-if="row.getCanExpand()"
            color="neutral"
            variant="ghost"
            size="xs"
            :icon="row.getIsExpanded() ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'"
            :aria-label="row.getIsExpanded()
              ? t('system.menus.collapseRow')
              : t('system.menus.expandRow')"
            :aria-expanded="row.getIsExpanded()"
            :data-testid="`menus-toggle-${row.original.code}`"
            @click="row.toggleExpanded()"
          />
          <span
            v-else
            class="inline-block w-6"
          />
          <span class="font-medium text-default">{{ row.original.title }}</span>
        </div>
      </template>

      <template #code-cell="{ row }">
        <code class="text-sm">{{ row.original.code }}</code>
      </template>

      <template #icon-cell="{ row }">
        <div
          v-if="row.original.icon"
          class="flex items-center gap-1"
          data-testid="menus-icon"
          :data-icon="row.original.icon"
        >
          <UIcon
            :name="row.original.icon"
            class="size-4"
          />
          <span class="text-xs text-muted">{{ row.original.icon }}</span>
        </div>
        <span
          v-else
          class="text-muted"
        >—</span>
      </template>

      <template #menu_item_type-cell="{ row }">
        <UBadge
          :color="typeColor(row.original.menu_item_type)"
          variant="subtle"
          size="sm"
          :label="typeLabel(row.original.menu_item_type)"
          data-testid="menus-type"
          :data-type="row.original.menu_item_type ?? 'dir'"
        />
      </template>

      <template #path-cell="{ row }">
        <span class="text-muted">{{ menuLink(row.original) }}</span>
      </template>

      <template #weight-cell="{ row }">
        <span>{{ row.original.weight }}</span>
      </template>

      <template #visibility-cell="{ row }">
        <span
          v-if="row.original.visibility_permission_id"
          class="text-muted"
          data-testid="menus-visibility"
          :data-permission-id="row.original.visibility_permission_id"
        >{{ visibilityTitle(row.original) }}</span>
        <span
          v-else
          class="text-muted"
          data-testid="menus-visibility"
        >—</span>
      </template>

      <template #status-cell="{ row }">
        <UBadge
          :color="row.original.status ? 'success' : 'neutral'"
          variant="subtle"
          size="sm"
          :label="row.original.status
            ? t('system.menus.enabled')
            : t('system.menus.disabled')"
        />
      </template>

      <template #actions-cell="{ row }">
        <div class="flex items-center gap-1">
          <UButton
            v-if="canUpdate"
            icon="i-lucide-pencil"
            color="neutral"
            variant="ghost"
            size="sm"
            :aria-label="t('system.menus.edit')"
            @click="openEdit(row.original)"
          />
          <UButton
            v-if="canDelete"
            icon="i-lucide-trash-2"
            color="error"
            variant="ghost"
            size="sm"
            :aria-label="t('system.menus.delete')"
            @click="openDelete(row.original)"
          />
        </div>
      </template>

      <template #empty>
        <span data-testid="menus-empty">{{ t('system.menus.empty') }}</span>
      </template>
    </UTable>

    <!-- 分页器 -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <USelect
        :model-value="queryParams.limit"
        :items="PAGE_SIZES.map(size => ({
          label: t('system.menus.pagination.perPage', { size }),
          value: size,
        }))"
        class="w-36"
        data-testid="menus-page-size"
        @update:model-value="onLimitChange"
      />
      <UPagination
        :page="queryParams.page"
        :items-per-page="queryParams.limit"
        :total="count"
        data-testid="menus-pagination"
        @update:page="onPageChange"
      />
    </div>

    <!-- 删除确认弹窗 -->
    <UModal
      v-model:open="deleteModalOpen"
      :title="t('system.menus.deleteModal.title')"
      :dismissible="!deleting"
    >
      <template #body>
        <p>
          {{ deleteMessage }}
        </p>
      </template>
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton
            color="neutral"
            variant="outline"
            :label="t('common.cancel')"
            :disabled="deleting"
            @click="deleteModalOpen = false"
          />
          <UButton
            color="error"
            :loading="deleting"
            :label="t('system.menus.deleteModal.confirm')"
            @click="confirmDelete"
          />
        </div>
      </template>
    </UModal>

    <!-- 新增 / 编辑弹窗 -->
    <MenuFormModal
      v-model:open="formOpen"
      :menu="editingMenu"
      :parent-title="editingParentTitle"
      :visibility-permission-label="editingPermissionLabel"
      @saved="refreshAfterChange()"
    />
  </div>
</template>
