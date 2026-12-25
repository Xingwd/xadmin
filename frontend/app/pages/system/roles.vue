<script setup lang="ts">
import type { TableColumn } from '@nuxt/ui'
import { UBadge, UButton, UCheckbox, USwitch } from '#components'
import { RolesService, type RolePublic } from '~/client'
import { PERMISSIONS } from '~/utils/permissions'

definePageMeta({ layout: 'default' })

const { t } = useI18n()
const { hasPermission } = usePermission()

const canCreate = computed(() => hasPermission(PERMISSIONS.SYSTEM_ROLE_CREATE))
const canUpdate = computed(() => hasPermission(PERMISSIONS.SYSTEM_ROLE_UPDATE))
const canDelete = computed(() => hasPermission(PERMISSIONS.SYSTEM_ROLE_DELETE))

const page = ref(1)
const limit = ref(10)
const quickSearch = ref('')
const searchInput = ref('')
const orderBy = ref<string>('sort')
const orderDirection = ref<'asc' | 'desc'>('asc')

const sorting = computed(() => {
  if (!orderBy.value) return []
  return [{ id: orderBy.value, desc: orderDirection.value === 'desc' }]
})

const {
  data: roles,
  status,
  error,
  refresh,
} = useAsyncData(
  'system-roles',
  async () => {
    const result = await RolesService.readRoles({
      query: {
        skip: (page.value - 1) * limit.value,
        limit: limit.value,
        order_by: orderBy.value || null,
        order_direction: orderDirection.value,
        quick_search: quickSearch.value || null,
      },
    })
    if (!result.response?.ok || !result.data) {
      throw result.error ?? new Error('Failed to load roles')
    }
    return result.data
  },
  {
    watch: [page, limit, quickSearch, orderBy, orderDirection],
  },
)

const rows = computed(() => roles.value?.data ?? [])
const total = computed(() => roles.value?.count ?? 0)
const isLoading = computed(() => status.value === 'pending')
const hasError = computed(() => status.value === 'error')

const selectedIds = ref<string[]>([])

watch([page, quickSearch, orderBy, orderDirection, limit], () => {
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
  selectedIds.value = checked ? rows.value.map((role) => role.id) : []
}

const allSelectedOnPage = computed(
  () =>
    rows.value.length > 0 &&
    rows.value.every((role) => selectedIds.value.includes(role.id)),
)

const someSelectedOnPage = computed(
  () =>
    selectedIds.value.length > 0 &&
    rows.value.some((role) => selectedIds.value.includes(role.id)) &&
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

function resetSearch() {
  searchInput.value = ''
  quickSearch.value = ''
  page.value = 1
}

const formOpen = ref(false)
const editingRole = ref<RolePublic | null>(null)
const deleteOpen = ref(false)
const deletingRole = ref<RolePublic | null>(null)
const batchDeleteOpen = ref(false)
const batchDeleting = ref(false)
const toast = useToast()

function openCreate() {
  editingRole.value = null
  formOpen.value = true
}

function openEdit(role: RolePublic) {
  editingRole.value = role
  formOpen.value = true
}

function openDelete(role: RolePublic) {
  deletingRole.value = role
  deleteOpen.value = true
}

function openBatchDelete() {
  if (selectedIds.value.length === 0) return
  batchDeleteOpen.value = true
}

async function confirmBatchDelete() {
  if (batchDeleting.value || selectedIds.value.length === 0) return
  batchDeleting.value = true
  try {
    await unwrapRequest(
      RolesService.deleteRolesBatch({ body: { ids: selectedIds.value } }),
      t('roles.errors.deleteFailed'),
    )
    toast.add({ title: t('roles.messages.batchDeleted'), color: 'success' })
    batchDeleteOpen.value = false
    selectedIds.value = []
    await refresh()
  } catch (error) {
    toast.add({
      title: getApiErrorDetail(error) ?? t('roles.errors.operationFailed'),
      color: 'error',
    })
  } finally {
    batchDeleting.value = false
  }
}

const togglingIds = ref<Set<string>>(new Set())

async function toggleRoleStatus(role: RolePublic) {
  if (!canUpdate.value || togglingIds.value.has(role.id)) return
  const nextStatus = role.status === 'disabled' ? 'enabled' : 'disabled'
  togglingIds.value = new Set(togglingIds.value).add(role.id)
  try {
    await unwrapRequest(
      RolesService.updateRole({
        path: { id: role.id },
        body: { status: nextStatus },
      }),
      t('roles.errors.operationFailed'),
    )
    toast.add({ title: t('roles.messages.updated'), color: 'success' })
    await refresh()
  } catch (error) {
    toast.add({
      title: getApiErrorDetail(error) ?? t('roles.errors.operationFailed'),
      color: 'error',
    })
  } finally {
    const next = new Set(togglingIds.value)
    next.delete(role.id)
    togglingIds.value = next
  }
}

async function onChanged() {
  await refresh()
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

const columns = computed<TableColumn<RolePublic>[]>(() => {
  const cols: TableColumn<RolePublic>[] = []
  if (canDelete.value) {
    cols.push({
      id: 'select',
      header: () =>
        h(UCheckbox, {
          modelValue: allCheckboxValue.value,
          'aria-label': t('roles.table.selectAll'),
          'data-testid': 'role-select-all',
          'onUpdate:modelValue': (value: unknown) =>
            selectAllOnPage(value === true),
        }),
      cell: ({ row }) =>
        h(UCheckbox, {
          modelValue: selectedIds.value.includes(row.original.id),
          'aria-label': t('roles.table.selectRow', { name: row.original.name }),
          'data-testid': `role-select-${row.original.code}`,
          'onUpdate:modelValue': (value: unknown) =>
            toggleRow(row.original.id, value === true),
        }),
    })
  }
  cols.push(
    {
      id: 'name',
      accessorKey: 'name',
      header: () => sortableHeader('name', t('roles.table.name')),
      cell: ({ row }) =>
        h('span', { class: 'font-medium text-highlighted' }, row.original.name),
    },
    {
      id: 'code',
      accessorKey: 'code',
      header: () => sortableHeader('code', t('roles.table.code')),
      cell: ({ row }) =>
        h('span', { class: 'font-mono text-xs text-muted' }, row.original.code),
    },
    {
      id: 'status',
      accessorKey: 'status',
      header: t('roles.table.status'),
      cell: ({ row }) => {
        const enabled = row.original.status !== 'disabled'
        return h('div', { class: 'flex items-center gap-2' }, [
          canUpdate.value
            ? h(USwitch, {
                modelValue: enabled,
                size: 'sm',
                'aria-label': t('roles.table.toggleStatus', { name: row.original.name }),
                'data-testid': `role-status-switch-${row.original.code}`,
                disabled: togglingIds.value.has(row.original.id),
                'onUpdate:modelValue': () => toggleRoleStatus(row.original),
              })
            : h(
                UBadge,
                {
                  color: enabled ? 'success' : 'warning',
                  variant: 'soft',
                  size: 'sm',
                },
                () => t(`roles.status.${enabled ? 'enabled' : 'disabled'}`),
              ),
        ])
      },
    },
    {
      id: 'permissions',
      header: t('roles.table.permissions'),
      cell: ({ row }) => {
        const permissions = row.original.permissions ?? []
        if (permissions.length === 0) {
          return h('span', { class: 'text-muted' }, t('roles.table.noPermissions'))
        }
        return h(
          'span',
          { class: 'text-muted' },
          t('roles.table.permissionsSummary', {
            title: permissions[0]?.title ?? '',
            count: permissions.length,
          }),
        )
      },
    },
    {
      id: 'users',
      header: t('roles.table.users'),
      cell: ({ row }) =>
        h(
          'span',
          { class: 'text-muted' },
          t('roles.table.usersCount', { count: row.original.users?.length ?? 0 }),
        ),
    },
    {
      id: 'sort',
      accessorKey: 'sort',
      header: () => sortableHeader('sort', t('roles.table.sort')),
      cell: ({ row }) => h('span', { class: 'text-muted' }, String(row.original.sort ?? 0)),
    },
    {
      id: 'actions',
      header: '',
    },
  )
  return cols
})

useSeoMeta({ title: () => `${t('shell.nav.roles')} - ${t('app.title')}` })
</script>

<template>
  <div class="flex flex-col gap-6">
    <UPageHeader
      :title="t('shell.nav.roles')"
      :description="t('roles.pageDescription')"
      class="border-b-0 py-0"
      :ui="{ wrapper: 'flex-col sm:flex-row sm:items-center sm:justify-between' }"
    >
      <template #links>
        <div class="flex flex-wrap items-center gap-2">
          <UInput
            v-model="searchInput"
            data-testid="role-search-input"
            icon="i-lucide-search"
            :placeholder="t('roles.searchPlaceholder')"
            class="w-56"
            @keyup.enter="onSearch"
          />
          <UButton
            color="neutral"
            variant="outline"
            icon="i-lucide-search"
            :label="t('roles.search')"
            data-testid="role-search-button"
            @click="onSearch"
          />
          <UButton
            v-if="quickSearch"
            color="neutral"
            variant="ghost"
            icon="i-lucide-x"
            :label="t('roles.reset')"
            data-testid="role-reset-button"
            @click="resetSearch"
          />
          <UButton
            color="neutral"
            variant="outline"
            icon="i-lucide-refresh-ccw"
            :label="t('roles.refresh')"
            :loading="isLoading"
            @click="refresh()"
          />
          <UButton
            v-if="canDelete"
            color="error"
            variant="outline"
            icon="i-lucide-trash-2"
            :label="t('roles.batchDelete')"
            :disabled="selectedIds.length === 0"
            data-testid="role-batch-delete-button"
            @click="openBatchDelete"
          />
          <UButton
            v-if="canCreate"
            icon="i-lucide-plus"
            :label="t('roles.add')"
            data-testid="role-add-button"
            @click="openCreate"
          />
        </div>
      </template>
    </UPageHeader>

    <div v-if="isLoading" data-testid="roles-loading" class="space-y-3">
      <USkeleton class="h-10 w-full" />
      <USkeleton v-for="n in 5" :key="n" class="h-12 w-full" />
    </div>

    <UCard v-else-if="hasError" data-testid="roles-error">
      <UEmpty
        icon="i-lucide-circle-alert"
        :title="t('roles.loadError')"
        :description="error?.message ?? t('roles.errors.operationFailed')"
      >
        <template #actions>
          <UButton :label="t('roles.retry')" icon="i-lucide-refresh-ccw" @click="refresh()" />
        </template>
      </UEmpty>
    </UCard>

    <UCard v-else-if="rows.length === 0">
      <UEmpty
        icon="i-lucide-shield"
        :title="t('roles.table.noRoles')"
        :description="t('roles.table.noRolesDescription')"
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
                v-if="canUpdate || canDelete"
                :items="[
                  [
                    ...(canUpdate
                      ? [
                          {
                            label: t('roles.actions.edit'),
                            icon: 'i-lucide-pencil',
                            onSelect: () => openEdit(row.original),
                          },
                        ]
                      : []),
                    ...(canDelete
                      ? [
                          {
                            label: t('roles.actions.delete'),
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
                  :aria-label="t('roles.actions.label')"
                  :data-testid="`role-actions-${row.original.code}`"
                />
              </UDropdownMenu>
            </div>
          </template>
        </UTable>
      </UCard>

      <div class="flex flex-col items-center justify-between gap-3 sm:flex-row">
        <span class="text-sm text-muted" data-testid="roles-total">
          {{ t('roles.table.total', { count: total }) }}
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

    <RolesRoleFormModal v-model:open="formOpen" :role="editingRole" @saved="onChanged" />
    <RolesRoleDeleteModal
      v-model:open="deleteOpen"
      :role="deletingRole"
      @deleted="onChanged"
    />

    <UModal
      v-model:open="batchDeleteOpen"
      :title="t('roles.batchDeleteConfirm.title')"
      :description="t('roles.batchDeleteConfirm.description', { count: selectedIds.length })"
      :dismissible="!batchDeleting"
    >
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton
            color="neutral"
            variant="outline"
            :disabled="batchDeleting"
            :label="t('roles.actions.cancel')"
            @click="batchDeleteOpen = false"
          />
          <UButton
            color="error"
            variant="solid"
            :loading="batchDeleting"
            :label="t('roles.batchDeleteConfirm.confirm')"
            data-testid="role-batch-delete-confirm"
            @click="confirmBatchDelete"
          />
        </div>
      </template>
    </UModal>
  </div>
</template>
