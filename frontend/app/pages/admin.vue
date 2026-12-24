<script setup lang="ts">
import type { TableColumn } from '@nuxt/ui'
import { UBadge } from '#components'
import { UsersService, type UserPublic } from '~/client'

definePageMeta({ layout: 'default' })

const { t } = useI18n()
const auth = useAuthStore()

const {
  data: users,
  status,
  error,
  refresh,
} = useAsyncData('admin-users', async () => {
  const result = await UsersService.readUsers({ query: { skip: 0, limit: 100 } })
  if (!result.response?.ok || !result.data) {
    throw result.error ?? new Error('Failed to load users')
  }
  return result.data
})

const rows = computed(() => users.value?.data ?? [])
const isLoading = computed(() => status.value === 'pending')
const hasError = computed(() => status.value === 'error')

const formOpen = ref(false)
const editingUser = ref<UserPublic | null>(null)
const deleteOpen = ref(false)
const deletingUser = ref<UserPublic | null>(null)

function openCreate() {
  editingUser.value = null
  formOpen.value = true
}

function openEdit(user: UserPublic) {
  editingUser.value = user
  formOpen.value = true
}

function openDelete(user: UserPublic) {
  deletingUser.value = user
  deleteOpen.value = true
}

async function onChanged() {
  await refresh()
}

const columns = computed<TableColumn<UserPublic>[]>(() => [
  {
    accessorKey: 'full_name',
    header: t('admin.table.fullName'),
    cell: ({ row }) =>
      h('div', { class: 'flex items-center gap-2' }, [
        h(
          'span',
          { class: row.original.full_name ? 'font-medium text-highlighted' : 'text-muted' },
          row.original.full_name || t('admin.table.na'),
        ),
        ...(row.original.id === auth.user?.id
          ? [h(UBadge, { color: 'neutral', variant: 'outline', size: 'sm' }, () => t('admin.table.you'))]
          : []),
      ]),
  },
  {
    accessorKey: 'email',
    header: t('admin.table.email'),
    cell: ({ row }) => h('span', { class: 'text-muted' }, row.original.email),
  },
  {
    accessorKey: 'is_superuser',
    header: t('admin.table.role'),
    cell: ({ row }) =>
      h(
        UBadge,
        {
          color: row.original.is_superuser ? 'primary' : 'neutral',
          variant: row.original.is_superuser ? 'solid' : 'soft',
          size: 'sm',
        },
        () => t(`admin.table.${row.original.is_superuser ? 'superuser' : 'user'}`),
      ),
  },
  {
    accessorKey: 'is_active',
    header: t('admin.table.status'),
    cell: ({ row }) =>
      h('div', { class: 'flex items-center gap-2' }, [
        h('span', {
          class: [
            'size-2 rounded-full',
            row.original.is_active ? 'bg-success' : 'bg-dimmed',
          ],
        }),
        h(
          'span',
          { class: row.original.is_active ? 'text-default' : 'text-muted' },
          t(`admin.table.${row.original.is_active ? 'active' : 'inactive'}`),
        ),
      ]),
  },
  {
    id: 'actions',
    header: '',
  },
])

useSeoMeta({ title: () => `${t('shell.nav.admin')} - ${t('app.title')}` })
</script>

<template>
  <div class="flex flex-col gap-6">
    <UPageHeader
      :title="t('shell.nav.admin')"
      :description="t('admin.pageDescription')"
      class="border-b-0 py-0"
      :ui="{ wrapper: 'flex-col sm:flex-row sm:items-center sm:justify-between' }"
    >
      <template #links>
        <UButton icon="i-lucide-user-plus" :label="t('admin.add')" @click="openCreate" />
      </template>
    </UPageHeader>

    <div v-if="isLoading" class="space-y-3">
      <USkeleton class="h-10 w-full" />
      <USkeleton v-for="n in 5" :key="n" class="h-12 w-full" />
    </div>

    <UCard v-else-if="hasError">
      <UEmpty
        icon="i-lucide-circle-alert"
        :title="t('admin.loadError')"
        :description="error?.message ?? t('admin.errors.operationFailed')"
      >
        <template #actions>
          <UButton :label="t('admin.retry')" icon="i-lucide-refresh-ccw" @click="refresh()" />
        </template>
      </UEmpty>
    </UCard>

    <UCard v-else-if="rows.length === 0">
      <UEmpty
        icon="i-lucide-users"
        :title="t('admin.table.noUsers')"
        :description="t('admin.pageDescription')"
      />
    </UCard>

    <UCard v-else :ui="{ body: 'p-0 sm:p-0' }">
      <UTable :data="rows" :columns="columns">
        <template #actions-cell="{ row }">
          <div v-if="row.original.id !== auth.user?.id" class="flex justify-end">
            <AdminUserActionsMenu
              :user="row.original"
              @edit="openEdit"
              @delete="openDelete"
            />
          </div>
        </template>
      </UTable>
    </UCard>

    <AdminUserFormModal
      v-model:open="formOpen"
      :user="editingUser"
      @saved="onChanged"
    />
    <AdminUserDeleteModal
      v-model:open="deleteOpen"
      :user="deletingUser"
      @deleted="onChanged"
    />
  </div>
</template>
