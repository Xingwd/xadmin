<script setup lang="ts">
import type { TableColumn } from '@nuxt/ui'
import { UBadge, UButton } from '#components'
import {
  PermissionsService,
  type PermissionOrigin,
  type PermissionPublic,
} from '~/client'
import { PERMISSIONS } from '~/utils/permissions'

definePageMeta({ layout: 'default' })

const { t } = useI18n()
const { hasPermission } = usePermission()

const canCreate = computed(() => hasPermission(PERMISSIONS.SYSTEM_PERMISSION_CREATE))
const canUpdate = computed(() => hasPermission(PERMISSIONS.SYSTEM_PERMISSION_UPDATE))
const canDelete = computed(() => hasPermission(PERMISSIONS.SYSTEM_PERMISSION_DELETE))

const page = ref(1)
const limit = ref(10)
const quickSearch = ref('')
const searchInput = ref('')
const originFilter = ref<'all' | PermissionOrigin>('all')
const orderBy = ref<string>('code')
const orderDirection = ref<'asc' | 'desc'>('asc')

const sorting = computed(() => {
  if (!orderBy.value) return []
  return [{ id: orderBy.value, desc: orderDirection.value === 'desc' }]
})

const {
  data: permissions,
  status,
  error,
  refresh,
} = useAsyncData(
  'system-permissions',
  async () => {
    const result = await PermissionsService.readPermissions({
      query: {
        skip: (page.value - 1) * limit.value,
        limit: limit.value,
        order_by: orderBy.value || null,
        order_direction: orderDirection.value,
        quick_search: quickSearch.value || null,
        origin: originFilter.value === 'all' ? null : originFilter.value,
        // 目录页需要同时展示启用与停用的权限，状态列才有意义
        active_only: false,
      },
    })
    if (!result.response?.ok || !result.data) {
      throw result.error ?? new Error('Failed to load permissions')
    }
    return result.data
  },
  {
    watch: [page, limit, quickSearch, originFilter, orderBy, orderDirection],
  },
)

const rows = computed(() => permissions.value?.data ?? [])
const total = computed(() => permissions.value?.count ?? 0)
const isLoading = computed(() => status.value === 'pending')
const hasError = computed(() => status.value === 'error')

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

function resetSearch() {
  searchInput.value = ''
  quickSearch.value = ''
  page.value = 1
}

function onOriginChange() {
  page.value = 1
}

const originFilterItems = computed(() => [
  { label: t('permissions.originFilter.all'), value: 'all' },
  { label: t('permissions.origin.system'), value: 'system' },
  { label: t('permissions.origin.custom'), value: 'custom' },
])

const formOpen = ref(false)
const editingPermission = ref<PermissionPublic | null>(null)
const deleteOpen = ref(false)
const deletingPermission = ref<PermissionPublic | null>(null)

function openCreate() {
  editingPermission.value = null
  formOpen.value = true
}

function openEdit(permission: PermissionPublic) {
  editingPermission.value = permission
  formOpen.value = true
}

function openDelete(permission: PermissionPublic) {
  deletingPermission.value = permission
  deleteOpen.value = true
}

async function onChanged() {
  await refresh()
  // 删除末页最后一行后回退到仍有数据的页，避免停在空页
  if (rows.value.length === 0 && page.value > 1) {
    page.value = Math.max(1, Math.ceil(total.value / limit.value))
  }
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

const columns = computed<TableColumn<PermissionPublic>[]>(() => [
  {
    id: 'code',
    accessorKey: 'code',
    header: () => sortableHeader('code', t('permissions.table.code')),
    cell: ({ row }) =>
      h('span', { class: 'font-mono text-xs text-highlighted' }, row.original.code),
  },
  {
    id: 'title',
    accessorKey: 'title',
    header: () => sortableHeader('title', t('permissions.table.title')),
    cell: ({ row }) => h('span', { class: 'font-medium text-highlighted' }, row.original.title),
  },
  {
    id: 'description',
    accessorKey: 'description',
    header: t('permissions.table.description'),
    cell: ({ row }) => {
      const description = row.original.description
      return description
        ? h('span', { class: 'text-muted' }, description)
        : h('span', { class: 'text-dimmed' }, t('permissions.table.noDescription'))
    },
  },
  {
    id: 'origin',
    accessorKey: 'origin',
    header: t('permissions.table.origin'),
    cell: ({ row }) => {
      const isSystem = row.original.origin === 'system'
      return h(
        UBadge,
        {
          color: isSystem ? 'neutral' : 'success',
          variant: 'soft',
          size: 'sm',
          'data-testid': `permission-origin-${row.original.code}`,
        },
        () => t(`permissions.origin.${row.original.origin}`),
      )
    },
  },
  {
    id: 'menu',
    header: t('permissions.table.menu'),
    cell: ({ row }) =>
      h(
        'span',
        { class: row.original.menu_title ? 'text-muted' : 'text-dimmed' },
        row.original.menu_title ?? t('permissions.table.ungrouped'),
      ),
  },
  {
    id: 'status',
    accessorKey: 'is_active',
    header: t('permissions.table.status'),
    cell: ({ row }) => {
      const active = row.original.is_active
      return h(
        UBadge,
        {
          color: active ? 'success' : 'warning',
          variant: 'soft',
          size: 'sm',
        },
        () => t(`permissions.status.${active ? 'active' : 'inactive'}`),
      )
    },
  },
  {
    id: 'actions',
    header: '',
  },
])

useSeoMeta({ title: () => `${t('shell.nav.permissions')} - ${t('app.title')}` })
</script>

<template>
  <div class="flex flex-col gap-6">
    <UPageHeader
      :title="t('shell.nav.permissions')"
      :description="t('permissions.pageDescription')"
      class="border-b-0 py-0"
      :ui="{ wrapper: 'flex-col sm:flex-row sm:items-center sm:justify-between' }"
    >
      <template #links>
        <div class="flex flex-wrap items-center gap-2">
          <UInput
            v-model="searchInput"
            data-testid="permission-search-input"
            icon="i-lucide-search"
            :placeholder="t('permissions.searchPlaceholder')"
            class="w-56"
            @keyup.enter="onSearch"
          />
          <UButton
            color="neutral"
            variant="outline"
            icon="i-lucide-search"
            :label="t('permissions.search')"
            data-testid="permission-search-button"
            @click="onSearch"
          />
          <UButton
            v-if="quickSearch"
            color="neutral"
            variant="ghost"
            icon="i-lucide-x"
            :label="t('permissions.reset')"
            data-testid="permission-reset-button"
            @click="resetSearch"
          />
          <USelect
            v-model="originFilter"
            :items="originFilterItems"
            value-key="value"
            :aria-label="t('permissions.originFilter.label')"
            data-testid="permission-origin-filter"
            class="w-40"
            @update:model-value="onOriginChange"
          />
          <UButton
            color="neutral"
            variant="outline"
            icon="i-lucide-refresh-ccw"
            :label="t('permissions.refresh')"
            :loading="isLoading"
            @click="refresh()"
          />
          <UButton
            v-if="canCreate"
            icon="i-lucide-plus"
            :label="t('permissions.add')"
            data-testid="permission-add-button"
            @click="openCreate"
          />
        </div>
      </template>
    </UPageHeader>

    <div v-if="isLoading" data-testid="permissions-loading" class="space-y-3">
      <USkeleton class="h-10 w-full" />
      <USkeleton v-for="n in 5" :key="n" class="h-12 w-full" />
    </div>

    <UCard v-else-if="hasError" data-testid="permissions-error">
      <UEmpty
        icon="i-lucide-circle-alert"
        :title="t('permissions.loadError')"
        :description="error?.message ?? t('permissions.errors.operationFailed')"
      >
        <template #actions>
          <UButton
            :label="t('permissions.retry')"
            icon="i-lucide-refresh-ccw"
            @click="refresh()"
          />
        </template>
      </UEmpty>
    </UCard>

    <UCard v-else-if="rows.length === 0">
      <UEmpty
        icon="i-lucide-lock"
        :title="t('permissions.table.noPermissions')"
        :description="t('permissions.table.noPermissionsDescription')"
      />
    </UCard>

    <template v-else>
      <UCard :ui="{ body: 'p-0 sm:p-0' }">
        <UTable
          :data="rows"
          :columns="columns"
          :sorting="sorting"
          :sorting-options="{ manualSorting: true, enableSortingRemoval: false }"
        >
          <template #actions-cell="{ row }">
            <div class="flex justify-end">
              <UDropdownMenu
                v-if="canUpdate || (canDelete && row.original.origin === 'custom')"
                :items="[
                  [
                    ...(canUpdate
                      ? [
                          {
                            label: t('permissions.actions.edit'),
                            icon: 'i-lucide-pencil',
                            onSelect: () => openEdit(row.original),
                          },
                        ]
                      : []),
                    ...(canDelete && row.original.origin === 'custom'
                      ? [
                          {
                            label: t('permissions.actions.delete'),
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
                  :aria-label="t('permissions.actions.label')"
                  :data-testid="`permission-actions-${row.original.code}`"
                />
              </UDropdownMenu>
            </div>
          </template>
        </UTable>
      </UCard>

      <div class="flex flex-col items-center justify-between gap-3 sm:flex-row">
        <span class="text-sm text-muted" data-testid="permissions-total">
          {{ t('permissions.table.total', { count: total }) }}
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

    <PermissionsPermissionFormModal
      v-model:open="formOpen"
      :permission="editingPermission"
      @saved="onChanged"
    />
    <PermissionsPermissionDeleteModal
      v-model:open="deleteOpen"
      :permission="deletingPermission"
      @deleted="onChanged"
    />
  </div>
</template>
