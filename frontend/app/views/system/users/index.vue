<script setup lang="ts">
import type { DropdownMenuItem, TableColumn } from '@nuxt/ui'
import type { LocationQueryValue } from 'vue-router'
import { UButton } from '#components'
import type { UserPublic } from '~/client'
import { UsersService } from '~/client'
import { getApiErrorMessage } from '~/utils/session'
import UserFormModal from './UserFormModal.vue'

defineOptions({ name: 'SystemUsersView' })

const PAGE_SIZES = [10, 20, 50, 100] as const
const DEFAULT_PAGE = 1
const DEFAULT_LIMIT = 10
const DEFAULT_QUICK_SEARCH = ''
const DEFAULT_ORDER_BY = 'created_at'
const DEFAULT_ORDER_DIRECTION = 'desc'
const SORTABLE_FIELDS = [
  'email',
  'full_name',
  'source',
  'is_active',
  'is_superuser',
  'last_login_at',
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
  = | { kind: 'single', user: UserPublic }
    | { kind: 'batch', ids: string[] }
    | null

const { t, locale } = useI18n()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const userStore = useUserStore()
const { can } = usePermission()

const canCreate = computed(() => can('system:user:create'))
const canUpdate = computed(() => can('system:user:update'))
const canDelete = computed(() => can('system:user:delete'))
const currentUserId = computed(() => userStore.user?.id)

// 列定义：纯数据内联在页面顶部；富交互与排序表头全部走具名槽。
const columns = computed<TableColumn<UserPublic>[]>(() => [
  { id: 'select', header: t('system.users.columns.select'), enableSorting: false, enableHiding: false },
  { id: 'email', accessorKey: 'email', header: t('system.users.columns.email'), enableSorting: true },
  { id: 'full_name', accessorKey: 'full_name', header: t('system.users.columns.full_name'), enableSorting: true },
  { id: 'roles', header: t('system.users.columns.roles'), enableSorting: false },
  { id: 'source', accessorKey: 'source', header: t('system.users.columns.source'), enableSorting: true },
  { id: 'is_active', accessorKey: 'is_active', header: t('system.users.columns.is_active'), enableSorting: true },
  { id: 'is_superuser', accessorKey: 'is_superuser', header: t('system.users.columns.is_superuser'), enableSorting: true },
  { id: 'last_login_at', accessorKey: 'last_login_at', header: t('system.users.columns.last_login_at'), enableSorting: true },
  { id: 'updated_at', accessorKey: 'updated_at', header: t('system.users.columns.updated_at'), enableSorting: true },
  { id: 'created_at', accessorKey: 'created_at', header: t('system.users.columns.created_at'), enableSorting: true },
  { id: 'actions', header: t('system.users.columns.actions'), enableSorting: false, enableHiding: false },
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
  data: usersPage,
  status,
  error,
  refresh,
} = useAsyncData(
  'system-users',
  () => UsersService.readUsers({ query: apiQuery.value }),
  { watch: [() => route.query] },
)

const rows = computed<UserPublic[]>(() => usersPage.value?.data ?? [])
const count = computed(() => usersPage.value?.count ?? 0)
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

// 行内启停：只提交 is_active，自带行级 loading。
const switchingIds = ref<string[]>([])

async function toggleActive(user: UserPublic, active: boolean) {
  if (switchingIds.value.includes(user.id)) return
  switchingIds.value = [...switchingIds.value, user.id]
  try {
    await UsersService.updateUser({
      path: { id: user.id },
      body: { is_active: active },
    })
    await refresh()
  }
  catch (err) {
    toast.add({
      title: t('system.users.toast.saveFailed', { message: getApiErrorMessage(err) }),
      color: 'error',
      icon: 'i-lucide-circle-alert',
    })
  }
  finally {
    switchingIds.value = switchingIds.value.filter(id => id !== user.id)
  }
}

// 新增 / 编辑弹窗。
const formOpen = ref(false)
const editingUser = ref<UserPublic | null>(null)

function openCreate() {
  editingUser.value = null
  formOpen.value = true
}

function openEdit(user: UserPublic) {
  editingUser.value = user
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
    return t('system.users.deleteModal.single', { email: target.user.email })
  }
  return t('system.users.deleteModal.batch', { count: target.ids.length })
})

function openDelete(user: UserPublic) {
  deleteTarget.value = { kind: 'single', user }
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
        await UsersService.deleteUser({ path: { id: target.user.id } })
        toast.add({
          title: t('system.users.toast.deleted'),
          color: 'success',
          icon: 'i-lucide-circle-check',
        })
      }
      catch (err) {
        toast.add({
          title: t('system.users.toast.deleteFailed', { message: getApiErrorMessage(err) }),
          color: 'error',
          icon: 'i-lucide-circle-alert',
        })
      }
    }
    else {
      const ids = target.ids.filter(id => id !== currentUserId.value)
      const results = await Promise.allSettled(
        ids.map(id => UsersService.deleteUser({ path: { id } })),
      )
      const failed = results.filter(result => result.status === 'rejected').length
      if (failed > 0) {
        toast.add({
          title: t('system.users.toast.deletePartial', { count: failed }),
          color: 'error',
          icon: 'i-lucide-circle-alert',
        })
      }
      else if (ids.length > 0) {
        toast.add({
          title: t('system.users.toast.deleted'),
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
          :aria-label="t('system.users.refresh')"
          :loading="loading"
          @click="refresh()"
        />
        <UButton
          v-if="canCreate"
          icon="i-lucide-plus"
          :label="t('system.users.add')"
          @click="openCreate"
        />
        <UButton
          v-if="canDelete && selectedCount > 0"
          icon="i-lucide-trash-2"
          color="error"
          :label="`${t('system.users.batchDelete')} (${selectedCount})`"
          @click="openBatchDelete"
        />
      </div>

      <div class="flex items-center gap-2">
        <UInput
          :model-value="searchText"
          icon="i-lucide-search"
          :placeholder="t('system.users.searchPlaceholder')"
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
            :aria-label="t('system.users.toggleColumns')"
          />
        </UDropdownMenu>
      </div>
    </div>

    <!-- 错误态 -->
    <UAlert
      v-if="loadError"
      color="error"
      icon="i-lucide-circle-alert"
      :title="t('system.users.loadFailed')"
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
      :empty="t('system.users.empty')"
      :get-row-id="(row: UserPublic) => row.id"
      :sorting-options="{ manualSorting: true }"
      data-testid="users-table"
    >
      <template #select-header>
        <UCheckbox
          :model-value="headerCheckboxValue"
          :aria-label="t('system.users.selectAll')"
          data-testid="users-select-all"
          @update:model-value="onToggleAll"
        />
      </template>
      <template #select-cell="{ row }">
        <UCheckbox
          :model-value="row.getIsSelected()"
          :aria-label="t('system.users.selectRow')"
          :data-testid="`users-select-${row.original.id}`"
          @update:model-value="value => row.toggleSelected(value === true)"
        />
      </template>

      <template #email-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.users.columns.email')"
          :column="headerColumn"
        />
      </template>
      <template #full_name-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.users.columns.full_name')"
          :column="headerColumn"
        />
      </template>
      <template #source-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.users.columns.source')"
          :column="headerColumn"
        />
      </template>
      <template #is_active-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.users.columns.is_active')"
          :column="headerColumn"
        />
      </template>
      <template #is_superuser-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.users.columns.is_superuser')"
          :column="headerColumn"
        />
      </template>
      <template #last_login_at-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.users.columns.last_login_at')"
          :column="headerColumn"
        />
      </template>
      <template #updated_at-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.users.columns.updated_at')"
          :column="headerColumn"
        />
      </template>
      <template #created_at-header="{ column: headerColumn }">
        <SortButton
          :label="t('system.users.columns.created_at')"
          :column="headerColumn"
        />
      </template>

      <template #full_name-cell="{ row }">
        <span class="text-muted">{{ row.original.full_name || '—' }}</span>
      </template>

      <template #roles-cell="{ row }">
        <div
          v-if="row.original.roles?.length"
          class="flex flex-wrap gap-1"
        >
          <UBadge
            v-for="role in row.original.roles"
            :key="role.id"
            color="primary"
            variant="subtle"
            size="sm"
            :label="role.name"
          />
        </div>
        <span
          v-else
          class="text-muted"
        >{{ t('system.users.noRoles') }}</span>
      </template>

      <template #source-cell="{ row }">
        <UBadge
          :color="row.original.source === 'signup' ? 'success' : 'neutral'"
          variant="subtle"
          size="sm"
          :label="row.original.source === 'signup'
            ? t('system.users.sourceSignup')
            : t('system.users.sourceSystem')"
        />
      </template>

      <template #is_active-cell="{ row }">
        <USwitch
          v-if="canUpdate"
          :model-value="row.original.is_active ?? true"
          :loading="switchingIds.includes(row.original.id)"
          :aria-label="t('system.users.toggleActive')"
          @update:model-value="value => toggleActive(row.original, value === true)"
        />
        <UBadge
          v-else
          :color="row.original.is_active ? 'success' : 'neutral'"
          variant="subtle"
          size="sm"
          :label="row.original.is_active
            ? t('system.users.active')
            : t('system.users.inactive')"
        />
      </template>

      <template #is_superuser-cell="{ row }">
        <UBadge
          :color="row.original.is_superuser ? 'error' : 'neutral'"
          variant="subtle"
          size="sm"
          :label="row.original.is_superuser
            ? t('system.users.superuser')
            : t('system.users.normalUser')"
        />
      </template>

      <template #last_login_at-cell="{ row }">
        {{ formatDateTime(row.original.last_login_at) }}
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
            :aria-label="t('system.users.edit')"
            @click="openEdit(row.original)"
          />
          <UButton
            v-if="canDelete && row.original.id !== currentUserId"
            icon="i-lucide-trash-2"
            color="error"
            variant="ghost"
            size="sm"
            :aria-label="t('system.users.delete')"
            @click="openDelete(row.original)"
          />
        </div>
      </template>
    </UTable>

    <!-- 分页器 -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <USelect
        :model-value="queryParams.limit"
        :items="PAGE_SIZES.map(size => ({
          label: t('system.users.pagination.perPage', { size }),
          value: size,
        }))"
        class="w-36"
        data-testid="users-page-size"
        @update:model-value="onLimitChange"
      />
      <UPagination
        :page="queryParams.page"
        :items-per-page="queryParams.limit"
        :total="count"
        data-testid="users-pagination"
        @update:page="onPageChange"
      />
    </div>

    <!-- 删除确认弹窗（单行与批量共用） -->
    <UModal
      v-model:open="deleteModalOpen"
      :title="t('system.users.deleteModal.title')"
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
            :label="t('system.users.deleteModal.confirm')"
            @click="confirmDelete"
          />
        </div>
      </template>
    </UModal>

    <!-- 新增 / 编辑弹窗 -->
    <UserFormModal
      v-model:open="formOpen"
      :user="editingUser"
      @saved="refresh()"
    />
  </div>
</template>
