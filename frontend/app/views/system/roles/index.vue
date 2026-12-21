<script setup lang="ts">
import type { DropdownMenuItem, TableColumn } from '@nuxt/ui'
import type { LocationQueryValue } from 'vue-router'
import { UButton } from '#components'
import type { RolePublic } from '~/client'
import { RolesService } from '~/client'
import { getApiErrorMessage } from '~/utils/session'
import RoleFormModal from './RoleFormModal.vue'

defineOptions({ name: 'SystemRolesView' })

const PAGE_SIZES = [10, 20, 50, 100] as const
const DEFAULT_PAGE = 1
const DEFAULT_LIMIT = 10
const DEFAULT_QUICK_SEARCH = ''
const DEFAULT_ORDER_BY = 'sort'
const DEFAULT_ORDER_DIRECTION = 'asc'
const SORTABLE_FIELDS = [
  'name',
  'code',
  'status',
  'sort',
  'updated_at',
  'created_at',
] as const
const DEFAULT_ORDER_FIELD: SortableField = DEFAULT_ORDER_BY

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

type DeleteTarget
  = | { kind: 'single', role: RolePublic }
    | { kind: 'batch', ids: string[] }
    | null

const { t, locale } = useI18n()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const { can } = usePermission()

const canCreate = computed(() => can('system:role:create'))
const canUpdate = computed(() => can('system:role:update'))
const canDelete = computed(() => can('system:role:delete'))

// 列定义：纯数据内联在页面顶部；富交互与排序表头全部走具名槽。
const columns = computed<TableColumn<RolePublic>[]>(() => [
  { id: 'select', header: t('system.roles.columns.select'), enableSorting: false, enableHiding: false },
  { id: 'name', accessorKey: 'name', header: t('system.roles.columns.name'), enableSorting: true },
  { id: 'code', accessorKey: 'code', header: t('system.roles.columns.code'), enableSorting: true },
  { id: 'description', accessorKey: 'description', header: t('system.roles.columns.description'), enableSorting: false },
  { id: 'status', accessorKey: 'status', header: t('system.roles.columns.status'), enableSorting: true },
  { id: 'permissions', header: t('system.roles.columns.permissions'), enableSorting: false },
  { id: 'users', header: t('system.roles.columns.users'), enableSorting: false },
  { id: 'sort', accessorKey: 'sort', header: t('system.roles.columns.sort'), enableSorting: true },
  { id: 'updated_at', accessorKey: 'updated_at', header: t('system.roles.columns.updated_at'), enableSorting: true },
  { id: 'created_at', accessorKey: 'created_at', header: t('system.roles.columns.created_at'), enableSorting: true },
  { id: 'actions', header: t('system.roles.columns.actions'), enableSorting: false, enableHiding: false },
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
  data: rolesPage,
  status,
  error,
  refresh,
} = useAsyncData(
  'system-roles',
  () => RolesService.readRoles({ query: apiQuery.value }),
  { watch: [() => route.query] },
)

const rows = computed<RolePublic[]>(() => rolesPage.value?.data ?? [])
const count = computed(() => rolesPage.value?.count ?? 0)
const loading = computed(() => status.value === 'pending')
const loadError = computed(() => (status.value === 'error' ? getApiErrorMessage(error.value) : ''))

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

// 行选择：查询条件变化时清空。
const rowSelection = ref<Record<string, boolean>>({})
const selectedIds = computed(() =>
  Object.keys(rowSelection.value).filter(id => rowSelection.value[id]),
)
const selectedCount = computed(() => selectedIds.value.length)
const allPageSelected = computed(() =>
  rows.value.length > 0 && rows.value.every(row => rowSelection.value[row.id]),
)
const somePageSelected = computed(() =>
  !allPageSelected.value && rows.value.some(row => rowSelection.value[row.id]),
)
const headerCheckboxValue = computed<boolean | 'indeterminate'>(() =>
  allPageSelected.value ? true : (somePageSelected.value ? 'indeterminate' : false),
)

function onToggleAll(value: boolean | 'indeterminate') {
  rowSelection.value = value === true
    ? Object.fromEntries(rows.value.map(row => [row.id, true]))
    : {}
}

watch(queryParams, () => {
  rowSelection.value = {}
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

// 新增 / 编辑弹窗。
const formOpen = ref(false)
const editingRole = ref<RolePublic | null>(null)

function openCreate() {
  editingRole.value = null
  formOpen.value = true
}

function openEdit(role: RolePublic) {
  editingRole.value = role
  formOpen.value = true
}

// 删除：单行与批量共用同一个确认弹窗。
const deleteTarget = ref<DeleteTarget>(null)
const deleting = ref(false)

const deleteModalOpen = computed({
  get: () => deleteTarget.value !== null,
  set: (value: boolean) => {
    if (!value) deleteTarget.value = null
  },
})

const deleteMessage = computed(() => {
  const target = deleteTarget.value
  if (!target) return ''
  if (target.kind === 'single') {
    return t('system.roles.deleteModal.single', { name: target.role.name })
  }
  return t('system.roles.deleteModal.batch', { count: target.ids.length })
})

function openDelete(role: RolePublic) {
  deleteTarget.value = { kind: 'single', role }
}

function openBatchDelete() {
  deleteTarget.value = { kind: 'batch', ids: [...selectedIds.value] }
}

async function confirmDelete() {
  if (deleting.value) return
  const target = deleteTarget.value
  if (!target) return
  deleting.value = true
  try {
    if (target.kind === 'single') {
      try {
        await RolesService.deleteRole({ path: { id: target.role.id } })
        toast.add({
          title: t('system.roles.toast.deleted'),
          color: 'success',
          icon: 'i-lucide-circle-check',
        })
      }
      catch (err) {
        toast.add({
          title: t('system.roles.toast.deleteFailed', { message: getApiErrorMessage(err) }),
          color: 'error',
          icon: 'i-lucide-circle-alert',
        })
      }
    }
    else {
      const results = await Promise.allSettled(
        target.ids.map(id => RolesService.deleteRole({ path: { id } })),
      )
      const failed = results.filter(result => result.status === 'rejected').length
      if (failed > 0) {
        toast.add({
          title: t('system.roles.toast.deletePartial', { count: failed }),
          color: 'error',
          icon: 'i-lucide-circle-alert',
        })
      }
      else if (target.ids.length > 0) {
        toast.add({
          title: t('system.roles.toast.deleted'),
          color: 'success',
          icon: 'i-lucide-circle-check',
        })
      }
      rowSelection.value = {}
    }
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
          :aria-label="t('system.roles.refresh')"
          :loading="loading"
          @click="refresh()"
        />
        <UButton
          v-if="canCreate"
          icon="i-lucide-plus"
          :label="t('system.roles.add')"
          @click="openCreate"
        />
        <UButton
          v-if="canDelete && selectedCount > 0"
          icon="i-lucide-trash-2"
          color="error"
          :label="`${t('system.roles.batchDelete')} (${selectedCount})`"
          @click="openBatchDelete"
        />
      </div>

      <div class="flex items-center gap-2">
        <UInput
          :model-value="searchText"
          icon="i-lucide-search"
          :placeholder="t('system.roles.searchPlaceholder')"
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
            :aria-label="t('system.roles.toggleColumns')"
          />
        </UDropdownMenu>
      </div>
    </div>

    <!-- 错误态 -->
    <UAlert
      v-if="loadError"
      color="error"
      icon="i-lucide-circle-alert"
      :title="t('system.roles.loadFailed')"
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

    <!-- 表格 -->
    <UTable
      v-else
      v-model:sorting="sorting"
      v-model:row-selection="rowSelection"
      v-model:column-visibility="columnVisibility"
      :data="rows"
      :columns="columns"
      :loading="loading"
      :empty="t('system.roles.empty')"
      :get-row-id="(row: RolePublic) => row.id"
      :sorting-options="{ manualSorting: true }"
      data-testid="roles-table"
    >
      <template #select-header>
        <UCheckbox
          :model-value="headerCheckboxValue"
          :aria-label="t('system.roles.selectAll')"
          data-testid="roles-select-all"
          @update:model-value="onToggleAll"
        />
      </template>
      <template #select-cell="{ row }">
        <UCheckbox
          :model-value="row.getIsSelected()"
          :aria-label="t('system.roles.selectRow')"
          :data-testid="`roles-select-${row.original.id}`"
          @update:model-value="value => row.toggleSelected(value === true)"
        />
      </template>

      <template #name-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.roles.columns.name')"
          :column="headerColumn"
        />
      </template>
      <template #code-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.roles.columns.code')"
          :column="headerColumn"
        />
      </template>
      <template #status-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.roles.columns.status')"
          :column="headerColumn"
        />
      </template>
      <template #sort-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.roles.columns.sort')"
          :column="headerColumn"
        />
      </template>
      <template #updated_at-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.roles.columns.updated_at')"
          :column="headerColumn"
        />
      </template>
      <template #created_at-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.roles.columns.created_at')"
          :column="headerColumn"
        />
      </template>

      <template #description-cell="{ row }">
        <span class="text-muted">{{ row.original.description || '—' }}</span>
      </template>

      <template #status-cell="{ row }">
        <UBadge
          :color="row.original.status === 'disabled' ? 'neutral' : 'success'"
          variant="subtle"
          size="sm"
          :label="row.original.status === 'disabled'
            ? t('system.roles.disabled')
            : t('system.roles.enabled')"
        />
      </template>

      <template #permissions-cell="{ row }">
        <span
          v-if="row.original.permissions?.length"
          data-testid="roles-permission-count"
          :data-count="row.original.permissions.length"
        >{{ t('system.roles.permissionCount', { count: row.original.permissions.length }) }}</span>
        <span
          v-else
          class="text-muted"
          data-testid="roles-permission-count"
          data-count="0"
        >{{ t('system.roles.none') }}</span>
      </template>

      <template #users-cell="{ row }">
        <span
          v-if="row.original.users?.length"
          data-testid="roles-user-count"
          :data-count="row.original.users.length"
        >{{ t('system.roles.userCount', { count: row.original.users.length }) }}</span>
        <span
          v-else
          class="text-muted"
          data-testid="roles-user-count"
          data-count="0"
        >{{ t('system.roles.none') }}</span>
      </template>

      <template #updated_at-cell="{ row }">
        {{ formatDateTime(row.original.updated_at) }}
      </template>
      <template #created_at-cell="{ row }">
        {{ formatDateTime(row.original.created_at) }}
      </template>

      <template #actions-cell="{ row }">
        <div class="flex items-center gap-1">
          <UButton
            v-if="canUpdate"
            icon="i-lucide-pencil"
            color="neutral"
            variant="ghost"
            size="sm"
            :aria-label="t('system.roles.edit')"
            @click="openEdit(row.original)"
          />
          <UButton
            v-if="canDelete"
            icon="i-lucide-trash-2"
            color="error"
            variant="ghost"
            size="sm"
            :aria-label="t('system.roles.delete')"
            @click="openDelete(row.original)"
          />
        </div>
      </template>

      <template #empty>
        <span data-testid="roles-empty">{{ t('system.roles.empty') }}</span>
      </template>
    </UTable>

    <!-- 分页器 -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <USelect
        :model-value="queryParams.limit"
        :items="PAGE_SIZES.map(size => ({
          label: t('system.roles.pagination.perPage', { size }),
          value: size,
        }))"
        class="w-36"
        data-testid="roles-page-size"
        @update:model-value="onLimitChange"
      />
      <UPagination
        :page="queryParams.page"
        :items-per-page="queryParams.limit"
        :total="count"
        data-testid="roles-pagination"
        @update:page="onPageChange"
      />
    </div>

    <!-- 删除确认弹窗（单行与批量共用） -->
    <UModal
      v-model:open="deleteModalOpen"
      :title="t('system.roles.deleteModal.title')"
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
            :label="t('system.roles.deleteModal.confirm')"
            @click="confirmDelete"
          />
        </div>
      </template>
    </UModal>

    <!-- 新增 / 编辑弹窗 -->
    <RoleFormModal
      v-model:open="formOpen"
      :role="editingRole"
      @saved="refresh()"
    />
  </div>
</template>
