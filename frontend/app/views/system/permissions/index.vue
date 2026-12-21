<script setup lang="ts">
import type { DropdownMenuItem, TableColumn } from '@nuxt/ui'
import { getGroupedRowModel } from '@tanstack/vue-table'
import type { LocationQueryValue } from 'vue-router'
import { UButton } from '#components'
import type { PermissionPublic } from '~/client'
import { PermissionsService } from '~/client'
import { getApiErrorMessage } from '~/utils/session'
import PermissionFormModal from './PermissionFormModal.vue'

defineOptions({ name: 'SystemPermissionsView' })

const PAGE_SIZES = [10, 20, 50, 100] as const
const DEFAULT_PAGE = 1
const DEFAULT_LIMIT = 10
const DEFAULT_QUICK_SEARCH = ''
const DEFAULT_ORDER_BY = 'code'
const DEFAULT_ORDER_DIRECTION = 'asc'
const SORTABLE_FIELDS = [
  'code',
  'title',
  'origin',
  'is_active',
  'updated_at',
  'created_at',
] as const
const DEFAULT_ORDER_FIELD: SortableField = DEFAULT_ORDER_BY
const GROUP_COLUMN_ID = 'menu_id'

type SortableField = (typeof SORTABLE_FIELDS)[number]
type OrderDirection = 'asc' | 'desc'
type PageSize = (typeof PAGE_SIZES)[number]

function isSortableField(value: string | null | undefined): value is SortableField {
  return (SORTABLE_FIELDS as readonly string[]).includes(value ?? '')
}

function isPageSize(value: number): value is PageSize {
  return (PAGE_SIZES as readonly number[]).includes(value)
}

interface QueryState {
  page: number
  limit: PageSize
  quick_search: string
  order_by: SortableField
  order_direction: OrderDirection
}

interface SortState {
  id: string
  desc: boolean
}

interface SortableColumn {
  getIsSorted: () => false | 'asc' | 'desc'
  toggleSorting: (desc?: boolean) => void
}

type SortIcon
  = | 'i-lucide-arrow-up'
    | 'i-lucide-arrow-down'
    | 'i-lucide-arrow-up-down'

const { t, locale } = useI18n()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const { can } = usePermission()

const canCreate = computed(() => can('system:permission:create'))
const canUpdate = computed(() => can('system:permission:update'))
const canDelete = computed(() => can('system:permission:delete'))

// 列定义：纯数据内联在页面顶部；富交互与排序表头全部走具名槽。
// menu_id 仅作客户端分组键（分组标识用菜单 id，避免同名菜单被合并），
// groupedColumnMode: 'remove' 使其不出现在表格列中；分组标题取菜单标题。
const columns = computed<TableColumn<PermissionPublic>[]>(() => [
  { id: 'code', accessorKey: 'code', header: t('system.permissions.columns.code'), enableSorting: true },
  { id: 'title', accessorKey: 'title', header: t('system.permissions.columns.title'), enableSorting: true },
  { id: 'origin', accessorKey: 'origin', header: t('system.permissions.columns.origin'), enableSorting: true },
  { id: 'description', accessorKey: 'description', header: t('system.permissions.columns.description'), enableSorting: false },
  { id: 'is_active', accessorKey: 'is_active', header: t('system.permissions.columns.is_active'), enableSorting: true },
  { id: 'updated_at', accessorKey: 'updated_at', header: t('system.permissions.columns.updated_at'), enableSorting: true },
  { id: 'created_at', accessorKey: 'created_at', header: t('system.permissions.columns.created_at'), enableSorting: true },
  { id: 'actions', header: t('system.permissions.columns.actions'), enableSorting: false, enableHiding: false },
  {
    id: GROUP_COLUMN_ID,
    accessorFn: row => row.menu_id ?? '',
    header: '',
    enableSorting: false,
    enableHiding: false,
  },
])

const groupingOptions = {
  groupedColumnMode: 'remove' as const,
  getGroupedRowModel: getGroupedRowModel(),
}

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

function readOrderBy(value: LocationQueryValue | LocationQueryValue[] | undefined): SortableField {
  const raw = queryString(value)
  return isSortableField(raw) ? raw : DEFAULT_ORDER_FIELD
}

function readOrderDirection(
  value: LocationQueryValue | LocationQueryValue[] | undefined,
): OrderDirection {
  const raw = queryString(value)
  return raw === 'asc' || raw === 'desc' ? raw : DEFAULT_ORDER_DIRECTION
}

// route.query 是查询状态的唯一来源；非法值静默回落到默认。
const queryParams = computed<QueryState>(() => ({
  page: readPage(route.query.page),
  limit: readLimit(route.query.limit),
  quick_search: queryString(route.query.quick_search) ?? DEFAULT_QUICK_SEARCH,
  order_by: readOrderBy(route.query.order_by),
  order_direction: readOrderDirection(route.query.order_direction),
}))

const apiQuery = computed(() => ({
  skip: (queryParams.value.page - 1) * queryParams.value.limit,
  limit: queryParams.value.limit,
  quick_search: queryParams.value.quick_search || undefined,
  order_by: queryParams.value.order_by,
  order_direction: queryParams.value.order_direction,
}))

function updateQuery(patch: Partial<QueryState>) {
  const next: QueryState = { ...queryParams.value, ...patch }
  const query: Record<string, string> = {}
  if (next.page !== DEFAULT_PAGE) query.page = String(next.page)
  if (next.limit !== DEFAULT_LIMIT) query.limit = String(next.limit)
  if (next.quick_search !== DEFAULT_QUICK_SEARCH) query.quick_search = next.quick_search
  if (next.order_by !== DEFAULT_ORDER_BY) query.order_by = next.order_by
  if (next.order_direction !== DEFAULT_ORDER_DIRECTION) query.order_direction = next.order_direction
  void router.replace({ query })
}

const {
  data: permissionsPage,
  status,
  error,
  refresh,
} = useAsyncData(
  'system-permissions',
  () => PermissionsService.readPermissions({ query: apiQuery.value }),
  { watch: [() => route.query] },
)

const rows = computed<PermissionPublic[]>(() => permissionsPage.value?.data ?? [])
const count = computed(() => permissionsPage.value?.count ?? 0)
const loading = computed(() => status.value === 'pending')
const loadError = computed(() => (status.value === 'error' ? getApiErrorMessage(error.value) : ''))

// 分组展开状态：以分组行 id 为键，默认全部展开；查询条件变化时恢复为全部展开。
// 不用 boolean true，因为 UTable 对叶行也会检查 getIsExpanded()，会多渲染空展开行。
const expanded = ref<Record<string, boolean>>({})

// 排序：URL 中的 order_by/order_direction 驱动 TanStack 的 sorting 状态。
const sorting = computed<SortState[]>({
  get: () => [{
    id: queryParams.value.order_by,
    desc: queryParams.value.order_direction === 'desc',
  }],
  set: (value) => {
    const first = value?.[0]
    updateQuery(
      first
        ? {
            order_by: isSortableField(first.id) ? first.id : DEFAULT_ORDER_FIELD,
            order_direction: first.desc ? 'desc' : 'asc',
            page: DEFAULT_PAGE,
          }
        : {
            order_by: DEFAULT_ORDER_FIELD,
            order_direction: DEFAULT_ORDER_DIRECTION,
            page: DEFAULT_PAGE,
          },
    )
  },
})

function toggleSort(column: SortableColumn) {
  column.toggleSorting(column.getIsSorted() === 'asc')
}

function sortIcon(column: SortableColumn): SortIcon {
  const sorted = column.getIsSorted()
  if (sorted === 'asc') return 'i-lucide-arrow-up'
  if (sorted === 'desc') return 'i-lucide-arrow-down'
  return 'i-lucide-arrow-up-down'
}

// 本页内联的排序表头按钮（#43）：只渲染 UTable 的 aria-sort 所对应的列头。
const SortButton = defineComponent({
  props: {
    label: { type: String, required: true },
    column: { type: Object as PropType<SortableColumn>, required: true },
  },
  setup(props) {
    return () => h(UButton, {
      color: 'neutral',
      variant: 'ghost',
      size: 'xs',
      label: props.label,
      trailingIcon: sortIcon(props.column),
      onClick: () => toggleSort(props.column),
    })
  },
})

function groupLabel(row: { original: PermissionPublic }): string {
  return row.original.menu_title || t('common.ungrouped')
}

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

watch(queryParams, () => {
  expanded.value = {}
})

watch(rows, (list) => {
  const next = { ...expanded.value }
  for (const row of list) {
    const key = `${GROUP_COLUMN_ID}:${row.menu_id ?? ''}`
    if (!(key in next)) next[key] = true
  }
  expanded.value = next
}, { immediate: true })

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

// 新增 / 编辑弹窗。
const formOpen = ref(false)
const editingPermission = ref<PermissionPublic | null>(null)

function openCreate() {
  editingPermission.value = null
  formOpen.value = true
}

function openEdit(permission: PermissionPublic) {
  editingPermission.value = permission
  formOpen.value = true
}

// 删除：仅 UI-only 权限；系统权限不渲染删除入口。
const deleteTarget = ref<PermissionPublic | null>(null)
const deleting = ref(false)

const deleteModalOpen = computed({
  get: () => deleteTarget.value !== null,
  set: (value: boolean) => {
    if (!value) deleteTarget.value = null
  },
})

const deleteMessage = computed(() =>
  deleteTarget.value
    ? t('system.permissions.deleteModal.single', { code: deleteTarget.value.code })
    : '',
)

function openDelete(permission: PermissionPublic) {
  deleteTarget.value = permission
}

async function confirmDelete() {
  if (deleting.value) return
  const target = deleteTarget.value
  if (!target) return
  deleting.value = true
  try {
    await PermissionsService.deletePermission({ path: { id: target.id } })
    toast.add({
      title: t('system.permissions.toast.deleted'),
      color: 'success',
      icon: 'i-lucide-circle-check',
    })
  }
  catch (err) {
    toast.add({
      title: t('system.permissions.toast.deleteFailed', { message: getApiErrorMessage(err) }),
      color: 'error',
      icon: 'i-lucide-circle-alert',
    })
  }
  finally {
    deleting.value = false
    deleteTarget.value = null
    await refresh()
  }
}

// 日期列统一格式化。
function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString(locale.value, { hour12: false })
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
          :aria-label="t('system.permissions.refresh')"
          :loading="loading"
          @click="refresh()"
        />
        <UButton
          v-if="canCreate"
          icon="i-lucide-plus"
          :label="t('system.permissions.add')"
          @click="openCreate"
        />
      </div>

      <div class="flex items-center gap-2">
        <UInput
          :model-value="searchText"
          icon="i-lucide-search"
          :placeholder="t('system.permissions.searchPlaceholder')"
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
            :aria-label="t('system.permissions.toggleColumns')"
          />
        </UDropdownMenu>
      </div>
    </div>

    <!-- 错误态 -->
    <UAlert
      v-if="loadError"
      color="error"
      icon="i-lucide-circle-alert"
      :title="t('system.permissions.loadFailed')"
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

    <!-- 表格：按菜单分组展示 -->
    <UTable
      v-else
      v-model:sorting="sorting"
      v-model:expanded="expanded"
      v-model:column-visibility="columnVisibility"
      :data="rows"
      :columns="columns"
      :grouping="[GROUP_COLUMN_ID]"
      :grouping-options="groupingOptions"
      :expanded-options="{ autoResetExpanded: false }"
      :loading="loading"
      :empty="t('system.permissions.empty')"
      :get-row-id="(row: PermissionPublic) => row.id"
      :sorting-options="{ manualSorting: true }"
      :ui="{ td: 'empty:p-0' }"
      data-testid="permissions-table"
    >
      <template #code-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.permissions.columns.code')"
          :column="headerColumn"
        />
      </template>
      <template #title-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.permissions.columns.title')"
          :column="headerColumn"
        />
      </template>
      <template #origin-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.permissions.columns.origin')"
          :column="headerColumn"
        />
      </template>
      <template #is_active-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.permissions.columns.is_active')"
          :column="headerColumn"
        />
      </template>
      <template #updated_at-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.permissions.columns.updated_at')"
          :column="headerColumn"
        />
      </template>
      <template #created_at-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.permissions.columns.created_at')"
          :column="headerColumn"
        />
      </template>

      <template #code-cell="{ row }">
        <div
          v-if="row.getIsGrouped()"
          class="flex items-center gap-2"
        >
          <UButton
            color="neutral"
            variant="ghost"
            size="xs"
            :icon="row.getIsExpanded() ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'"
            :aria-label="row.getIsExpanded()
              ? t('system.permissions.collapseGroup')
              : t('system.permissions.expandGroup')"
            :aria-expanded="row.getIsExpanded()"
            :data-testid="`permissions-group-toggle-${String(row.groupingValue || 'ungrouped')}`"
            @click="row.toggleExpanded()"
          />
          <span
            class="font-medium"
            data-testid="permissions-group-label"
            :data-group="String(row.groupingValue ?? '')"
          >{{ groupLabel(row) }}</span>
          <UBadge
            color="neutral"
            variant="subtle"
            size="sm"
            :label="t('system.permissions.groupCount', { count: row.subRows.length })"
            data-testid="permissions-group-count"
          />
        </div>
        <code
          v-else
          class="text-sm"
        >{{ row.original.code }}</code>
      </template>

      <template #title-cell="{ row }">
        <span v-if="!row.getIsGrouped()">{{ row.original.title }}</span>
      </template>

      <template #origin-cell="{ row }">
        <UBadge
          v-if="!row.getIsGrouped()"
          :color="row.original.origin === 'system' ? 'primary' : 'success'"
          variant="subtle"
          size="sm"
          :label="row.original.origin === 'system'
            ? t('system.permissions.origin.system')
            : t('system.permissions.origin.custom')"
          data-testid="permissions-origin"
          :data-origin="row.original.origin"
        />
      </template>

      <template #description-cell="{ row }">
        <span
          v-if="!row.getIsGrouped()"
          class="text-muted"
        >{{ row.original.description || '—' }}</span>
      </template>

      <template #is_active-cell="{ row }">
        <UBadge
          v-if="!row.getIsGrouped()"
          :color="row.original.is_active ? 'success' : 'neutral'"
          variant="subtle"
          size="sm"
          :label="row.original.is_active
            ? t('system.permissions.active')
            : t('system.permissions.inactive')"
        />
      </template>

      <template #updated_at-cell="{ row }">
        <span v-if="!row.getIsGrouped()">{{ formatDateTime(row.original.updated_at) }}</span>
      </template>
      <template #created_at-cell="{ row }">
        <span v-if="!row.getIsGrouped()">{{ formatDateTime(row.original.created_at) }}</span>
      </template>

      <template #actions-cell="{ row }">
        <div
          v-if="!row.getIsGrouped()"
          class="flex items-center gap-1"
        >
          <UButton
            v-if="canUpdate"
            icon="i-lucide-pencil"
            color="neutral"
            variant="ghost"
            size="sm"
            :aria-label="t('system.permissions.edit')"
            @click="openEdit(row.original)"
          />
          <UButton
            v-if="canDelete && row.original.origin === 'custom'"
            icon="i-lucide-trash-2"
            color="error"
            variant="ghost"
            size="sm"
            :aria-label="t('system.permissions.delete')"
            @click="openDelete(row.original)"
          />
        </div>
      </template>

      <template #empty>
        <span data-testid="permissions-empty">{{ t('system.permissions.empty') }}</span>
      </template>
    </UTable>

    <!-- 分页器 -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <USelect
        :model-value="queryParams.limit"
        :items="PAGE_SIZES.map(size => ({
          label: t('system.permissions.pagination.perPage', { size }),
          value: size,
        }))"
        class="w-36"
        data-testid="permissions-page-size"
        @update:model-value="onLimitChange"
      />
      <UPagination
        :page="queryParams.page"
        :items-per-page="queryParams.limit"
        :total="count"
        data-testid="permissions-pagination"
        @update:page="onPageChange"
      />
    </div>

    <!-- 删除确认弹窗（仅 UI-only 权限） -->
    <UModal
      v-model:open="deleteModalOpen"
      :title="t('system.permissions.deleteModal.title')"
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
            :label="t('system.permissions.deleteModal.confirm')"
            @click="confirmDelete"
          />
        </div>
      </template>
    </UModal>

    <!-- 新增 / 编辑弹窗 -->
    <PermissionFormModal
      v-model:open="formOpen"
      :permission="editingPermission"
      @saved="refresh()"
    />
  </div>
</template>
