<script setup lang="ts">
import type { TableColumn } from '@nuxt/ui'
import { UBadge, UButton, UCheckbox } from '#components'
import {
  OperationLogsService,
  type OperationLogPublic,
} from '~/client'
import { PERMISSIONS } from '~/utils/permissions'
import { getApiErrorDetail } from '~/utils/api-error'
import { formatDateTime } from '~/utils/datetime'

const { t, locale } = useI18n()
const { hasPermission } = usePermission()

const canDelete = computed(() => hasPermission(PERMISSIONS.SYSTEM_OPERATION_LOG_DELETE))

const page = ref(1)
const limit = ref(10)
const quickSearch = ref('')
const searchInput = ref('')
const methodFilter = ref<'all' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'>('all')
const statusFilter = ref<'all' | 'success' | 'redirect' | 'clientError' | 'serverError'>('all')
const orderBy = ref<string>('created_at')
const orderDirection = ref<'asc' | 'desc'>('desc')

const sorting = computed(() => {
  if (!orderBy.value) return []
  return [{ id: orderBy.value, desc: orderDirection.value === 'desc' }]
})

const statusClassFilter = computed<string | null>(() => {
  switch (statusFilter.value) {
    case 'success':
      return '2xx'
    case 'redirect':
      return '3xx'
    case 'clientError':
      return '4xx'
    case 'serverError':
      return '5xx'
    default:
      return null
  }
})

const {
  data: logs,
  status,
  error,
  refresh,
} = useAsyncData(
  'system-operation-logs',
  async () => {
    const result = await OperationLogsService.logsReadOperationLogs({
      query: {
        skip: (page.value - 1) * limit.value,
        limit: limit.value,
        order_by: orderBy.value || null,
        order_direction: orderDirection.value,
        quick_search: quickSearch.value || null,
        request_method: methodFilter.value === 'all' ? null : methodFilter.value,
        status_class: statusClassFilter.value,
      },
    })
    if (!result.response?.ok || !result.data) {
      throw result.error ?? new Error('Failed to load operation logs')
    }
    return result.data
  },
  {
    watch: [page, limit, quickSearch, methodFilter, statusFilter, orderBy, orderDirection],
  },
)

const rows = computed(() => logs.value?.data ?? [])
const total = computed(() => logs.value?.count ?? 0)
const isLoading = computed(() => status.value === 'pending')
const hasError = computed(() => status.value === 'error')

const selectedIds = ref<string[]>([])

watch([page, quickSearch, methodFilter, statusFilter, orderBy, orderDirection, limit], () => {
  selectedIds.value = []
})

function toggleRow(id: string, checked: boolean) {
  const next = new Set(selectedIds.value)
  if (checked) {
    next.add(id)
  } else {
    next.delete(id)
  }
  selectedIds.value = Array.from(next)
}

function selectAllOnPage(checked: boolean) {
  selectedIds.value = checked ? rows.value.map((log) => log.id) : []
}

const allSelectedOnPage = computed(
  () =>
    rows.value.length > 0 &&
    rows.value.every((log) => selectedIds.value.includes(log.id)),
)

const someSelectedOnPage = computed(
  () =>
    selectedIds.value.length > 0 &&
    rows.value.some((log) => selectedIds.value.includes(log.id)) &&
    !allSelectedOnPage.value,
)

const allCheckboxValue = computed<boolean | 'indeterminate'>(() => {
  if (allSelectedOnPage.value) return true
  if (someSelectedOnPage.value) return 'indeterminate'
  return false
})

function toggleSort(columnId: string) {
  if (orderBy.value === columnId) {
    orderDirection.value = orderDirection.value === 'asc' ? 'desc' : 'asc'
  } else {
    orderBy.value = columnId
    orderDirection.value = 'asc'
  }
  page.value = 1
}

function onSearch() {
  quickSearch.value = searchInput.value.trim()
  page.value = 1
}

function resetFilters() {
  searchInput.value = ''
  quickSearch.value = ''
  methodFilter.value = 'all'
  statusFilter.value = 'all'
  page.value = 1
}

function onFilterChange() {
  page.value = 1
}

const methodItems = computed(() => [
  { label: t('operationLogs.methodFilter.all'), value: 'all' },
  { label: 'POST', value: 'POST' },
  { label: 'PUT', value: 'PUT' },
  { label: 'PATCH', value: 'PATCH' },
  { label: 'DELETE', value: 'DELETE' },
])

const statusItems = computed(() => [
  { label: t('operationLogs.statusFilter.all'), value: 'all' },
  { label: t('operationLogs.statusFilter.success'), value: 'success' },
  { label: t('operationLogs.statusFilter.redirect'), value: 'redirect' },
  { label: t('operationLogs.statusFilter.clientError'), value: 'clientError' },
  { label: t('operationLogs.statusFilter.serverError'), value: 'serverError' },
])

const detailOpen = ref(false)
const viewingLog = ref<OperationLogPublic | null>(null)

const deleteOpen = ref(false)
const deletingLog = ref<OperationLogPublic | null>(null)

const batchDeleteOpen = ref(false)
const batchDeleting = ref(false)
const toast = useToast()

function openDetail(log: OperationLogPublic) {
  viewingLog.value = log
  detailOpen.value = true
}

function openDelete(log: OperationLogPublic) {
  deletingLog.value = log
  deleteOpen.value = true
}

function openBatchDelete() {
  if (selectedIds.value.length === 0) return
  batchDeleteOpen.value = true
}

async function onChanged() {
  await refresh()
  if (rows.value.length === 0 && page.value > 1) {
    page.value = Math.max(1, Math.ceil(total.value / limit.value))
  }
}

async function confirmBatchDelete() {
  if (batchDeleting.value || selectedIds.value.length === 0) return
  batchDeleting.value = true
  try {
    await unwrapRequest(
      OperationLogsService.logsDeleteOperationLogsBatch({
        body: { ids: selectedIds.value },
      }),
      t('operationLogs.errors.deleteFailed'),
    )
    toast.add({ title: t('operationLogs.messages.batchDeleted'), color: 'success' })
    batchDeleteOpen.value = false
    selectedIds.value = []
    await onChanged()
  } catch (error) {
    toast.add({
      title: getApiErrorDetail(error) ?? t('operationLogs.errors.operationFailed'),
      color: 'error',
    })
  } finally {
    batchDeleting.value = false
  }
}

function methodColor(method: string | null | undefined): 'primary' | 'success' | 'warning' | 'error' | 'neutral' {
  switch (method) {
    case 'POST':
      return 'success'
    case 'PUT':
    case 'PATCH':
      return 'warning'
    case 'DELETE':
      return 'error'
    case 'GET':
      return 'primary'
    default:
      return 'neutral'
  }
}

function statusColor(code: number | null | undefined): 'success' | 'warning' | 'error' | 'neutral' {
  if (code === null || code === undefined) return 'neutral'
  if (code < 300) return 'success'
  if (code < 400) return 'warning'
  return 'error'
}

const sortableHeader = (columnId: string, label: string) =>
  h(
    UButton,
    {
      color: 'neutral',
      variant: 'ghost',
      size: 'sm',
      label,
      class: '-mx-2.5',
      trailingIcon:
        orderBy.value === columnId
          ? orderDirection.value === 'asc'
            ? 'i-lucide-arrow-up-narrow-wide'
            : 'i-lucide-arrow-down-wide-narrow'
          : 'i-lucide-arrow-up-down',
      onClick: () => toggleSort(columnId),
    },
    () => label,
  )

const columns = computed<TableColumn<OperationLogPublic>[]>(() => {
  const cols: TableColumn<OperationLogPublic>[] = []
  if (canDelete.value) {
    cols.push({
      id: 'select',
      header: () =>
        h(UCheckbox, {
          modelValue: allCheckboxValue.value,
          'aria-label': t('operationLogs.table.selectAll'),
          'data-testid': 'operation-log-select-all',
          'onUpdate:modelValue': (value: unknown) => selectAllOnPage(value === true),
        }),
      cell: ({ row }) =>
        h(UCheckbox, {
          modelValue: selectedIds.value.includes(row.original.id),
          'aria-label': t('operationLogs.table.selectRow', {
            id: row.original.id,
          }),
          'data-testid': `operation-log-select-${row.original.id}`,
          'onUpdate:modelValue': (value: unknown) =>
            toggleRow(row.original.id, value === true),
        }),
    })
  }
  cols.push(
    {
      id: 'created_at',
      accessorKey: 'created_at',
      header: () => sortableHeader('created_at', t('operationLogs.table.time')),
      cell: ({ row }) =>
        h(
          'span',
          {
            class: 'whitespace-nowrap text-muted',
            'data-testid': `operation-log-time-${row.original.id}`,
          },
          formatDateTime(row.original.created_at, locale.value),
        ),
    },
    {
      id: 'username',
      accessorKey: 'username',
      header: () => sortableHeader('username', t('operationLogs.table.username')),
      cell: ({ row }) =>
        h(
          'span',
          {
            class: 'font-medium text-highlighted',
            'data-testid': `operation-log-username-${row.original.id}`,
          },
          row.original.username || '—',
        ),
    },
    {
      id: 'title',
      accessorKey: 'title',
      header: () => sortableHeader('title', t('operationLogs.table.title')),
      cell: ({ row }) =>
        h(
          'span',
          {
            class: 'text-highlighted',
            'data-testid': `operation-log-title-${row.original.id}`,
          },
          row.original.title || '—',
        ),
    },
    {
      id: 'request_method',
      accessorKey: 'request_method',
      header: () => sortableHeader('request_method', t('operationLogs.table.requestMethod')),
      cell: ({ row }) =>
        h(
          UBadge,
          {
            color: methodColor(row.original.request_method),
            variant: 'soft',
            size: 'sm',
            'data-testid': `operation-log-method-${row.original.id}`,
          },
          () => row.original.request_method || '—',
        ),
    },
    {
      id: 'request_path',
      accessorKey: 'request_path',
      header: t('operationLogs.table.requestPath'),
      cell: ({ row }) =>
        h(
          'code',
          {
            class: 'font-mono text-xs text-muted',
            'data-testid': `operation-log-path-${row.original.id}`,
          },
          row.original.request_path || '—',
        ),
    },
    {
      id: 'response_status_code',
      accessorKey: 'response_status_code',
      header: () =>
        sortableHeader('response_status_code', t('operationLogs.table.statusCode')),
      cell: ({ row }) =>
        h(
          UBadge,
          {
            color: statusColor(row.original.response_status_code),
            variant: 'soft',
            size: 'sm',
            'data-testid': `operation-log-status-${row.original.id}`,
          },
          () =>
            row.original.response_status_code === null ||
            row.original.response_status_code === undefined
              ? '—'
              : String(row.original.response_status_code),
        ),
    },
    {
      id: 'menu_code',
      accessorKey: 'menu_code',
      header: t('operationLogs.table.menuCode'),
      cell: ({ row }) =>
        h(
          'span',
          {
            class: row.original.menu_code ? 'font-mono text-xs text-muted' : 'text-dimmed',
            'data-testid': `operation-log-menu-${row.original.id}`,
          },
          row.original.menu_code || '—',
        ),
    },
    {
      id: 'actions',
      header: '',
    },
  )
  return cols
})

useSeoMeta({ title: () => `${t('shell.nav.operationLogs')} - ${t('app.title')}` })
</script>

<template>
  <div class="flex flex-col gap-6">
    <UPageHeader
      :title="t('shell.nav.operationLogs')"
      :description="t('operationLogs.pageDescription')"
      class="border-b-0 py-0"
      :ui="{ wrapper: 'flex-col sm:flex-row sm:items-center sm:justify-between' }"
    >
      <template #links>
        <div class="flex flex-wrap items-center gap-2">
          <UInput
            v-model="searchInput"
            data-testid="operation-log-search-input"
            icon="i-lucide-search"
            :placeholder="t('operationLogs.searchPlaceholder')"
            class="w-56"
            @keyup.enter="onSearch"
          />
          <UButton
            color="neutral"
            variant="outline"
            icon="i-lucide-search"
            :label="t('operationLogs.search')"
            data-testid="operation-log-search-button"
            @click="onSearch"
          />
          <UButton
            v-if="quickSearch || methodFilter !== 'all' || statusFilter !== 'all'"
            color="neutral"
            variant="ghost"
            icon="i-lucide-x"
            :label="t('operationLogs.reset')"
            data-testid="operation-log-reset-button"
            @click="resetFilters"
          />
          <USelect
            v-model="methodFilter"
            :items="methodItems"
            value-key="value"
            :aria-label="t('operationLogs.methodFilter.label')"
            data-testid="operation-log-method-filter"
            class="w-36"
            @update:model-value="onFilterChange"
          />
          <USelect
            v-model="statusFilter"
            :items="statusItems"
            value-key="value"
            :aria-label="t('operationLogs.statusFilter.label')"
            data-testid="operation-log-status-filter"
            class="w-40"
            @update:model-value="onFilterChange"
          />
          <UButton
            color="neutral"
            variant="outline"
            icon="i-lucide-refresh-ccw"
            :label="t('operationLogs.refresh')"
            :loading="isLoading"
            @click="refresh()"
          />
          <UButton
            v-if="canDelete"
            color="error"
            variant="outline"
            icon="i-lucide-trash-2"
            :label="t('operationLogs.batchDelete')"
            :disabled="selectedIds.length === 0"
            data-testid="operation-log-batch-delete-button"
            @click="openBatchDelete"
          />
        </div>
      </template>
    </UPageHeader>

    <div v-if="isLoading" data-testid="operation-logs-loading" class="space-y-3">
      <USkeleton class="h-10 w-full" />
      <USkeleton v-for="n in 5" :key="n" class="h-12 w-full" />
    </div>

    <UCard v-else-if="hasError" data-testid="operation-logs-error">
      <UEmpty
        icon="i-lucide-circle-alert"
        :title="t('operationLogs.loadError')"
        :description="error?.message ?? t('operationLogs.errors.operationFailed')"
      >
        <template #actions>
          <UButton :label="t('operationLogs.retry')" icon="i-lucide-refresh-ccw" @click="refresh()" />
        </template>
      </UEmpty>
    </UCard>

    <UCard v-else-if="rows.length === 0">
      <UEmpty
        icon="i-lucide-scroll-text"
        :title="t('operationLogs.table.noLogs')"
        :description="t('operationLogs.table.noLogsDescription')"
      />
    </UCard>

    <template v-else>
      <UCard :ui="{ body: 'p-0 sm:p-0' }">
        <UTable
          :data="rows"
          :columns="columns"
          :sorting="sorting"
          :sorting-options="{ manualSorting: true, enableSortingRemoval: false }"
          data-testid="operation-logs-table"
        >
          <template #actions-cell="{ row }">
            <div class="flex justify-end">
              <UDropdownMenu
                :items="[
                  [
                    {
                      label: t('operationLogs.actions.detail'),
                      icon: 'i-lucide-eye',
                      onSelect: () => openDetail(row.original),
                    },
                    ...(canDelete
                      ? [
                          {
                            label: t('operationLogs.actions.delete'),
                            icon: 'i-lucide-trash-2',
                            color: 'error' as const,
                            onSelect: () => openDelete(row.original),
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
                  :aria-label="t('operationLogs.actions.label')"
                  :data-testid="`operation-log-actions-${row.original.id}`"
                />
              </UDropdownMenu>
            </div>
          </template>
        </UTable>
      </UCard>

      <div class="flex flex-col items-center justify-between gap-3 sm:flex-row">
        <span class="text-sm text-muted" data-testid="operation-logs-total">
          {{ t('operationLogs.table.total', { count: total }) }}
        </span>
        <UPagination
          v-model:page="page"
          :items-per-page="limit"
          :total="total"
          :sibling-count="1"
          show-edges
        />
      </div>
    </template>

    <OperationLogsDetailModal v-model:open="detailOpen" :log="viewingLog" />
    <OperationLogsDeleteModal
      v-model:open="deleteOpen"
      :log="deletingLog"
      @deleted="onChanged"
    />

    <UModal
      v-model:open="batchDeleteOpen"
      :title="t('operationLogs.batchDeleteConfirm.title')"
      :description="t('operationLogs.batchDeleteConfirm.description', { count: selectedIds.length })"
      :dismissible="!batchDeleting"
    >
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton
            color="neutral"
            variant="outline"
            :disabled="batchDeleting"
            :label="t('operationLogs.actions.cancel')"
            @click="batchDeleteOpen = false"
          />
          <UButton
            color="error"
            variant="solid"
            :loading="batchDeleting"
            :label="t('operationLogs.batchDeleteConfirm.confirm')"
            data-testid="operation-log-batch-delete-confirm"
            @click="confirmBatchDelete"
          />
        </div>
      </template>
    </UModal>
  </div>
</template>
