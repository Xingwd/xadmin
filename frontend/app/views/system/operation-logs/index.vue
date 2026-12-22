<script setup lang="ts">
import type { DropdownMenuItem, TableColumn } from '@nuxt/ui'
import type { LocationQueryValue } from 'vue-router'
import { UButton } from '#components'
import type { OperationLogPublic } from '~/client'
import { OperationLogsService } from '~/client'
import { getApiErrorMessage } from '~/utils/session'

defineOptions({ name: 'SystemOperationLogsView' })

const PAGE_SIZES = [10, 20, 50, 100] as const
const DEFAULT_PAGE = 1
const DEFAULT_LIMIT = 10
const DEFAULT_QUICK_SEARCH = ''
const DEFAULT_USER_EMAIL = ''
const DEFAULT_CREATED_AT_FROM = ''
const DEFAULT_CREATED_AT_TO = ''
const DEFAULT_ORDER_BY = 'created_at'
const DEFAULT_ORDER_DIRECTION = 'desc'
const SORTABLE_FIELDS = [
  'user_email',
  'title',
  'request_method',
  'request_path',
  'response_status_code',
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
  user_email: string
  created_at_from: string
  created_at_to: string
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

const canDelete = computed(() => can('system:operation-log:delete'))

// 列定义：纯数据内联在页面顶部；富交互与排序表头全部走具名槽。
const columns = computed<TableColumn<OperationLogPublic>[]>(() => [
  { id: 'user_email', accessorKey: 'user_email', header: t('system.operationLogs.columns.user_email'), enableSorting: true },
  { id: 'title', accessorKey: 'title', header: t('system.operationLogs.columns.title'), enableSorting: true },
  { id: 'request_method', accessorKey: 'request_method', header: t('system.operationLogs.columns.request_method'), enableSorting: true },
  { id: 'request_path', accessorKey: 'request_path', header: t('system.operationLogs.columns.request_path'), enableSorting: true },
  { id: 'response_status_code', accessorKey: 'response_status_code', header: t('system.operationLogs.columns.response_status_code'), enableSorting: true },
  { id: 'created_at', accessorKey: 'created_at', header: t('system.operationLogs.columns.created_at'), enableSorting: true },
  { id: 'actions', header: t('system.operationLogs.columns.actions'), enableSorting: false, enableHiding: false },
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

function readDate(value: LocationQueryValue | LocationQueryValue[] | undefined): string {
  const raw = queryString(value)
  return raw && /^\d{4}-\d{2}-\d{2}$/.test(raw) ? raw : ''
}

// route.query 是查询状态的唯一来源；非法值静默回落到默认。
const queryParams = computed<QueryState>(() => ({
  page: readPage(route.query.page),
  limit: readLimit(route.query.limit),
  quick_search: queryString(route.query.quick_search) ?? DEFAULT_QUICK_SEARCH,
  user_email: queryString(route.query.user_email) ?? DEFAULT_USER_EMAIL,
  created_at_from: readDate(route.query.created_at_from),
  created_at_to: readDate(route.query.created_at_to),
  order_by: readOrderBy(route.query.order_by),
  order_direction: readOrderDirection(route.query.order_direction),
}))

// 日期筛选是本地日历日（含首尾），换算成 UTC 时间点再交给后端。
function dayStartIso(day: string): string | undefined {
  if (!day) return undefined
  const date = new Date(`${day}T00:00:00`)
  if (Number.isNaN(date.getTime())) return undefined
  return date.toISOString()
}

function dayEndIso(day: string): string | undefined {
  if (!day) return undefined
  const date = new Date(`${day}T23:59:59.999`)
  if (Number.isNaN(date.getTime())) return undefined
  return date.toISOString()
}

const apiQuery = computed(() => ({
  skip: (queryParams.value.page - 1) * queryParams.value.limit,
  limit: queryParams.value.limit,
  quick_search: queryParams.value.quick_search || undefined,
  user_email: queryParams.value.user_email || undefined,
  created_at_from: dayStartIso(queryParams.value.created_at_from),
  created_at_to: dayEndIso(queryParams.value.created_at_to),
  order_by: queryParams.value.order_by,
  order_direction: queryParams.value.order_direction,
}))

function updateQuery(patch: Partial<QueryState>) {
  const next: QueryState = { ...queryParams.value, ...patch }
  const query: Record<string, string> = {}
  if (next.page !== DEFAULT_PAGE) query.page = String(next.page)
  if (next.limit !== DEFAULT_LIMIT) query.limit = String(next.limit)
  if (next.quick_search !== DEFAULT_QUICK_SEARCH) query.quick_search = next.quick_search
  if (next.user_email !== DEFAULT_USER_EMAIL) query.user_email = next.user_email
  if (next.created_at_from !== DEFAULT_CREATED_AT_FROM) query.created_at_from = next.created_at_from
  if (next.created_at_to !== DEFAULT_CREATED_AT_TO) query.created_at_to = next.created_at_to
  if (next.order_by !== DEFAULT_ORDER_BY) query.order_by = next.order_by
  if (next.order_direction !== DEFAULT_ORDER_DIRECTION) query.order_direction = next.order_direction
  void router.replace({ query })
}

const {
  data: logsPage,
  status,
  error,
  refresh,
} = useAsyncData(
  'system-operation-logs',
  () => OperationLogsService.logsReadOperationLogs({ query: apiQuery.value }),
  { watch: [() => route.query] },
)

const rows = computed<OperationLogPublic[]>(() => logsPage.value?.data ?? [])
const count = computed(() => logsPage.value?.count ?? 0)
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
  if (emailTimer) clearTimeout(emailTimer)
})

// 筛选：用户邮箱与时间范围，写回 URL 并回到第 1 页。
const emailFilter = ref(queryParams.value.user_email)
const fromFilter = ref(queryParams.value.created_at_from)
const toFilter = ref(queryParams.value.created_at_to)
let emailTimer: ReturnType<typeof setTimeout> | undefined

watch(() => queryParams.value.user_email, (value) => {
  if (value !== emailFilter.value) emailFilter.value = value
})
watch(() => queryParams.value.created_at_from, (value) => {
  if (value !== fromFilter.value) fromFilter.value = value
})
watch(() => queryParams.value.created_at_to, (value) => {
  if (value !== toFilter.value) toFilter.value = value
})

function applyFilters(patch: Partial<Pick<QueryState, 'user_email' | 'created_at_from' | 'created_at_to'>>) {
  updateQuery({ ...patch, page: DEFAULT_PAGE })
}

function flushEmailFilter() {
  if (emailTimer) {
    clearTimeout(emailTimer)
    emailTimer = undefined
  }
  if (emailFilter.value === queryParams.value.user_email) return
  applyFilters({ user_email: emailFilter.value })
}

function onEmailFilterInput(value: string | number) {
  emailFilter.value = String(value)
  if (emailTimer) clearTimeout(emailTimer)
  if (emailFilter.value === '') {
    flushEmailFilter()
    return
  }
  emailTimer = setTimeout(flushEmailFilter, 300)
}

function onEmailFilterEnter() {
  flushEmailFilter()
}

function clearEmailFilter() {
  emailFilter.value = ''
  flushEmailFilter()
}

function onFromChange(value: string | number) {
  fromFilter.value = String(value)
  applyFilters({ created_at_from: fromFilter.value })
}

function onToChange(value: string | number) {
  toFilter.value = String(value)
  applyFilters({ created_at_to: toFilter.value })
}

const hasFilters = computed(() =>
  queryParams.value.user_email !== ''
  || queryParams.value.created_at_from !== ''
  || queryParams.value.created_at_to !== ''
  || queryParams.value.quick_search !== '',
)

function clearFilters() {
  if (emailTimer) {
    clearTimeout(emailTimer)
    emailTimer = undefined
  }
  if (searchTimer) {
    clearTimeout(searchTimer)
    searchTimer = undefined
  }
  emailFilter.value = ''
  fromFilter.value = ''
  toFilter.value = ''
  searchText.value = ''
  updateQuery({
    quick_search: DEFAULT_QUICK_SEARCH,
    user_email: DEFAULT_USER_EMAIL,
    created_at_from: DEFAULT_CREATED_AT_FROM,
    created_at_to: DEFAULT_CREATED_AT_TO,
    page: DEFAULT_PAGE,
  })
}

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

// 详情弹窗。
const detailLog = ref<OperationLogPublic | null>(null)
const detailOpen = computed({
  get: () => detailLog.value !== null,
  set: (value: boolean) => {
    if (!value) detailLog.value = null
  },
})

function openDetail(log: OperationLogPublic) {
  detailLog.value = log
}

// 删除：确认后删除并刷新列表。
const deleteTarget = ref<OperationLogPublic | null>(null)
const deleting = ref(false)
const deleteModalOpen = computed({
  get: () => deleteTarget.value !== null,
  set: (value: boolean) => {
    if (!value) deleteTarget.value = null
  },
})

function openDelete(log: OperationLogPublic) {
  deleteTarget.value = log
}

async function confirmDelete() {
  if (deleting.value) return
  const target = deleteTarget.value
  if (!target) return
  deleting.value = true
  try {
    await OperationLogsService.logsDeleteOperationLog({ path: { id: target.id } })
    toast.add({
      title: t('system.operationLogs.toast.deleted'),
      color: 'success',
      icon: 'i-lucide-circle-check',
    })
  }
  catch (err) {
    toast.add({
      title: t('system.operationLogs.toast.deleteFailed', { message: getApiErrorMessage(err) }),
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

type MethodColor = 'neutral' | 'primary' | 'success' | 'warning' | 'error'

function methodColor(method: string | null | undefined): MethodColor {
  switch (method) {
    case 'POST':
      return 'success'
    case 'PUT':
    case 'PATCH':
      return 'warning'
    case 'DELETE':
      return 'error'
    default:
      return 'neutral'
  }
}

function statusColor(status: number | null | undefined): 'success' | 'error' | 'warning' {
  if (status == null) return 'warning'
  if (status >= 200 && status < 300) return 'success'
  if (status >= 400 && status < 500) return 'warning'
  return 'error'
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
          :aria-label="t('system.operationLogs.refresh')"
          :loading="loading"
          @click="refresh()"
        />
      </div>

      <div class="flex items-center gap-2">
        <UInput
          :model-value="searchText"
          icon="i-lucide-search"
          :placeholder="t('system.operationLogs.searchPlaceholder')"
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
            :aria-label="t('system.operationLogs.toggleColumns')"
          />
        </UDropdownMenu>
      </div>
    </div>

    <!-- 筛选栏 -->
    <div class="flex flex-wrap items-end gap-3">
      <UFormField
        :label="t('system.operationLogs.filters.userEmail')"
        class="w-64"
      >
        <UInput
          :model-value="emailFilter"
          :placeholder="t('system.operationLogs.filters.userEmailPlaceholder')"
          icon="i-lucide-mail"
          class="w-full"
          data-testid="operation-logs-filter-email"
          @update:model-value="onEmailFilterInput"
          @keydown.enter.prevent="onEmailFilterEnter"
        >
          <template
            v-if="emailFilter"
            #trailing
          >
            <UButton
              icon="i-lucide-x"
              color="neutral"
              variant="ghost"
              size="xs"
              :aria-label="t('common.clear')"
              @click="clearEmailFilter"
            />
          </template>
        </UInput>
      </UFormField>

      <UFormField :label="t('system.operationLogs.filters.from')">
        <UInput
          :model-value="fromFilter"
          type="date"
          icon="i-lucide-calendar"
          :max="toFilter || undefined"
          data-testid="operation-logs-filter-from"
          @update:model-value="onFromChange"
        />
      </UFormField>

      <UFormField :label="t('system.operationLogs.filters.to')">
        <UInput
          :model-value="toFilter"
          type="date"
          icon="i-lucide-calendar"
          :min="fromFilter || undefined"
          data-testid="operation-logs-filter-to"
          @update:model-value="onToChange"
        />
      </UFormField>

      <UButton
        v-if="hasFilters"
        icon="i-lucide-filter-x"
        color="neutral"
        variant="outline"
        :label="t('system.operationLogs.clearFilters')"
        @click="clearFilters"
      />
    </div>

    <!-- 错误态 -->
    <UAlert
      v-if="loadError"
      color="error"
      icon="i-lucide-circle-alert"
      :title="t('system.operationLogs.loadFailed')"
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
      v-model:column-visibility="columnVisibility"
      :data="rows"
      :columns="columns"
      :loading="loading"
      :empty="t('system.operationLogs.empty')"
      :get-row-id="(row: OperationLogPublic) => row.id"
      :sorting-options="{ manualSorting: true }"
      data-testid="operation-logs-table"
    >
      <template #user_email-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.operationLogs.columns.user_email')"
          :column="headerColumn"
        />
      </template>
      <template #title-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.operationLogs.columns.title')"
          :column="headerColumn"
        />
      </template>
      <template #request_method-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.operationLogs.columns.request_method')"
          :column="headerColumn"
        />
      </template>
      <template #request_path-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.operationLogs.columns.request_path')"
          :column="headerColumn"
        />
      </template>
      <template #response_status_code-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.operationLogs.columns.response_status_code')"
          :column="headerColumn"
        />
      </template>
      <template #created_at-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.operationLogs.columns.created_at')"
          :column="headerColumn"
        />
      </template>

      <template #user_email-cell="{ row }">
        <span data-testid="operation-logs-email">{{ row.original.user_email || '—' }}</span>
      </template>

      <template #title-cell="{ row }">
        <span>{{ row.original.title || '—' }}</span>
      </template>

      <template #request_method-cell="{ row }">
        <UBadge
          v-if="row.original.request_method"
          :color="methodColor(row.original.request_method)"
          variant="subtle"
          size="sm"
          :label="row.original.request_method"
        />
        <span
          v-else
          class="text-muted"
        >—</span>
      </template>

      <template #request_path-cell="{ row }">
        <code class="text-sm">{{ row.original.request_path || '—' }}</code>
      </template>

      <template #response_status_code-cell="{ row }">
        <UBadge
          v-if="row.original.response_status_code != null"
          :color="statusColor(row.original.response_status_code)"
          variant="subtle"
          size="sm"
          :label="String(row.original.response_status_code)"
        />
        <span
          v-else
          class="text-muted"
        >—</span>
      </template>

      <template #created_at-cell="{ row }">
        {{ formatDateTime(row.original.created_at) }}
      </template>

      <template #actions-cell="{ row }">
        <div class="flex items-center gap-1">
          <UButton
            icon="i-lucide-eye"
            color="neutral"
            variant="ghost"
            size="sm"
            :aria-label="t('system.operationLogs.viewDetail')"
            @click="openDetail(row.original)"
          />
          <UButton
            v-if="canDelete"
            icon="i-lucide-trash-2"
            color="error"
            variant="ghost"
            size="sm"
            :aria-label="t('system.operationLogs.delete')"
            @click="openDelete(row.original)"
          />
        </div>
      </template>

      <template #empty>
        <span data-testid="operation-logs-empty">{{ t('system.operationLogs.empty') }}</span>
      </template>
    </UTable>

    <!-- 分页器 -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <USelect
        :model-value="queryParams.limit"
        :items="PAGE_SIZES.map(size => ({
          label: t('system.operationLogs.pagination.perPage', { size }),
          value: size,
        }))"
        class="w-36"
        data-testid="operation-logs-page-size"
        @update:model-value="onLimitChange"
      />
      <UPagination
        :page="queryParams.page"
        :items-per-page="queryParams.limit"
        :total="count"
        data-testid="operation-logs-pagination"
        @update:page="onPageChange"
      />
    </div>

    <!-- 详情弹窗 -->
    <UModal
      v-model:open="detailOpen"
      :title="t('system.operationLogs.detail.title')"
    >
      <template #body>
        <dl
          v-if="detailLog"
          class="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-2 text-sm"
          data-testid="operation-logs-detail"
        >
          <dt class="text-muted">
            {{ t('system.operationLogs.detail.id') }}
          </dt>
          <dd class="break-all">
            {{ detailLog.id }}
          </dd>
          <dt class="text-muted">
            {{ t('system.operationLogs.detail.user_id') }}
          </dt>
          <dd class="break-all">
            {{ detailLog.user_id || '—' }}
          </dd>
          <dt class="text-muted">
            {{ t('system.operationLogs.detail.user_email') }}
          </dt>
          <dd>
            {{ detailLog.user_email || '—' }}
          </dd>
          <dt class="text-muted">
            {{ t('system.operationLogs.detail.action') }}
          </dt>
          <dd>
            {{ detailLog.title || '—' }}
          </dd>
          <dt class="text-muted">
            {{ t('system.operationLogs.detail.permission_code') }}
          </dt>
          <dd>
            {{ detailLog.permission_code || '—' }}
          </dd>
          <dt class="text-muted">
            {{ t('system.operationLogs.detail.menu_code') }}
          </dt>
          <dd>
            {{ detailLog.menu_code || '—' }}
          </dd>
          <dt class="text-muted">
            {{ t('system.operationLogs.detail.request_method') }}
          </dt>
          <dd>
            {{ detailLog.request_method || '—' }}
          </dd>
          <dt class="text-muted">
            {{ t('system.operationLogs.detail.request_path') }}
          </dt>
          <dd class="break-all">
            {{ detailLog.request_path || '—' }}
          </dd>
          <dt class="text-muted">
            {{ t('system.operationLogs.detail.request_query_params') }}
          </dt>
          <dd class="break-all">
            {{ detailLog.request_query_params || '—' }}
          </dd>
          <dt class="text-muted">
            {{ t('system.operationLogs.detail.response_status_code') }}
          </dt>
          <dd>
            {{ detailLog.response_status_code ?? '—' }}
          </dd>
          <dt class="text-muted">
            {{ t('system.operationLogs.detail.created_at') }}
          </dt>
          <dd>
            {{ formatDateTime(detailLog.created_at) }}
          </dd>
        </dl>
      </template>
      <template #footer>
        <div class="flex w-full justify-end">
          <UButton
            color="neutral"
            variant="outline"
            :label="t('system.operationLogs.detail.close')"
            data-testid="operation-logs-detail-close"
            @click="detailOpen = false"
          />
        </div>
      </template>
    </UModal>

    <!-- 删除确认弹窗 -->
    <UModal
      v-model:open="deleteModalOpen"
      :title="t('system.operationLogs.deleteModal.title')"
      :dismissible="!deleting"
    >
      <template #body>
        <p>
          {{ deleteTarget ? t('system.operationLogs.deleteModal.single', { title: deleteTarget.title || deleteTarget.id }) : '' }}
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
            :label="t('system.operationLogs.deleteModal.confirm')"
            @click="confirmDelete"
          />
        </div>
      </template>
    </UModal>
  </div>
</template>
