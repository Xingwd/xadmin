<script setup lang="ts">
import type { TableColumn } from '@nuxt/ui'
import { ItemsService, type ItemPublic } from '~/client'

definePageMeta({ layout: 'default' })

const { t } = useI18n()

const {
  data: items,
  status,
  error,
  refresh,
} = useAsyncData('items', async () => {
  const result = await ItemsService.readItems({ query: { skip: 0, limit: 100 } })
  if (!result.response?.ok || !result.data) {
    throw result.error ?? new Error('Failed to load items')
  }
  return result.data
})

const rows = computed(() => items.value?.data ?? [])
const isLoading = computed(() => status.value === 'pending')
const hasError = computed(() => status.value === 'error')

const formOpen = ref(false)
const editingItem = ref<ItemPublic | null>(null)
const deleteOpen = ref(false)
const deletingItem = ref<ItemPublic | null>(null)

function openCreate() {
  editingItem.value = null
  formOpen.value = true
}

function openEdit(item: ItemPublic) {
  editingItem.value = item
  formOpen.value = true
}

function openDelete(item: ItemPublic) {
  deletingItem.value = item
  deleteOpen.value = true
}

async function onChanged() {
  await refresh()
}

const columns = computed<TableColumn<ItemPublic>[]>(() => [
  {
    id: 'id',
    accessorKey: 'id',
    header: t('items.columns.id'),
    cell: ({ row }) => {
      const id = row.original.id
      return h('span', { class: 'font-mono text-xs text-muted', title: id }, `${id.slice(0, 8)}…`)
    },
  },
  {
    accessorKey: 'title',
    header: t('items.columns.title'),
    cell: ({ row }) => row.original.title,
  },
  {
    accessorKey: 'description',
    header: t('items.columns.description'),
    cell: ({ row }) => {
      const description = row.original.description
      return description
        ? description
        : h('span', { class: 'italic text-dimmed' }, t('items.columns.noDescription'))
    },
  },
  {
    id: 'actions',
    header: '',
  },
])

useSeoMeta({ title: () => `${t('shell.nav.items')} - ${t('app.title')}` })
</script>

<template>
  <div class="flex flex-col gap-6">
    <UPageHeader
      :title="t('shell.nav.items')"
      :description="t('items.pageDescription')"
      class="border-b-0 py-0"
      :ui="{ wrapper: 'flex-col sm:flex-row sm:items-center sm:justify-between' }"
    >
      <template #links>
        <UButton icon="i-lucide-plus" :label="t('items.add')" @click="openCreate" />
      </template>
    </UPageHeader>

    <div v-if="isLoading" data-testid="items-loading" class="space-y-3">
      <USkeleton class="h-10 w-full" />
      <USkeleton v-for="n in 5" :key="n" class="h-12 w-full" />
    </div>

    <UCard v-else-if="hasError" data-testid="items-error">
      <UEmpty
        icon="i-lucide-circle-alert"
        :title="t('items.loadError')"
        :description="error?.message ?? t('items.errors.operationFailed')"
      >
        <template #actions>
          <UButton :label="t('items.retry')" icon="i-lucide-refresh-ccw" @click="refresh()" />
        </template>
      </UEmpty>
    </UCard>

    <UCard v-else-if="rows.length === 0">
      <UEmpty
        icon="i-lucide-inbox"
        :title="t('items.empty.title')"
        :description="t('items.empty.description')"
      />
    </UCard>

    <UCard v-else :ui="{ body: 'p-0 sm:p-0' }">
      <UTable :data="rows" :columns="columns">
        <template #actions-cell="{ row }">
          <div class="flex justify-end">
            <ItemsItemActionsMenu
              :item="row.original"
              @edit="openEdit"
              @delete="openDelete"
            />
          </div>
        </template>
      </UTable>
    </UCard>

    <ItemsItemFormModal
      v-model:open="formOpen"
      :item="editingItem"
      @saved="onChanged"
    />
    <ItemsItemDeleteModal
      v-model:open="deleteOpen"
      :item="deletingItem"
      @deleted="onChanged"
    />
  </div>
</template>
