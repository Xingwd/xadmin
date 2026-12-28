<script setup lang="ts">
import { OperationLogsService, type OperationLogPublic } from '~/client'
import { formatDateTime } from '~/utils/datetime'
import { getApiErrorDetail } from '~/utils/api-error'

const props = defineProps<{
  log: OperationLogPublic | null
}>()

const open = defineModel<boolean>('open', { required: true })

const { t, locale } = useI18n()

// 列表行可能不包含全部字段，打开弹窗时按 id 拉取单条详情
const detail = ref<OperationLogPublic | null>(null)
const loading = ref(false)
const loadError = ref<string | null>(null)

async function loadDetail() {
  const id = props.log?.id
  detail.value = props.log
  loadError.value = null
  if (!id) return
  loading.value = true
  try {
    const result = await OperationLogsService.logsReadOperationLog({
      path: { id },
    })
    if (!result.response?.ok || !result.data) {
      throw result.error ?? new Error(t('operationLogs.errors.operationFailed'))
    }
    detail.value = result.data
  } catch (error) {
    loadError.value =
      getApiErrorDetail(error) ?? t('operationLogs.errors.operationFailed')
  } finally {
    loading.value = false
  }
}

watch(
  open,
  (isOpen) => {
    if (isOpen) void loadDetail()
  },
  { immediate: true },
)

const fields = computed(() => {
  const log = detail.value
  if (!log) return []
  return [
    { key: 'id', label: t('operationLogs.table.id'), value: log.id },
    { key: 'created_at', label: t('operationLogs.table.time'), value: formatDateTime(log.created_at, locale.value, t('operationLogs.detail.empty')) },
    { key: 'title', label: t('operationLogs.table.title'), value: log.title },
    { key: 'username', label: t('operationLogs.table.username'), value: log.username },
    { key: 'user_id', label: t('operationLogs.table.userId'), value: log.user_id },
    { key: 'menu_code', label: t('operationLogs.table.menuCode'), value: log.menu_code },
    { key: 'permission_code', label: t('operationLogs.table.permissionCode'), value: log.permission_code },
    { key: 'request_method', label: t('operationLogs.table.requestMethod'), value: log.request_method },
    { key: 'request_path', label: t('operationLogs.table.requestPath'), value: log.request_path },
    { key: 'request_query_params', label: t('operationLogs.table.queryParams'), value: log.request_query_params },
    {
      key: 'response_status_code',
      label: t('operationLogs.table.statusCode'),
      value:
        log.response_status_code === null || log.response_status_code === undefined
          ? null
          : String(log.response_status_code),
    },
  ]
})

function displayValue(value: string | null | undefined): string {
  return value === null || value === undefined || value === ''
    ? t('operationLogs.detail.empty')
    : value
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="t('operationLogs.detail.title')"
    :description="t('operationLogs.detail.description')"
    :ui="{ content: 'sm:max-w-2xl' }"
  >
    <template #body>
      <div v-if="loading && !detail" data-testid="operation-log-detail-loading" class="space-y-3">
        <USkeleton class="h-5 w-full" />
        <USkeleton class="h-5 w-3/4" />
        <USkeleton class="h-5 w-2/3" />
      </div>
      <UEmpty
        v-else-if="loadError"
        icon="i-lucide-circle-alert"
        :title="t('operationLogs.detail.loadError')"
        :description="loadError"
        data-testid="operation-log-detail-error"
      />
      <dl v-else class="grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2" data-testid="operation-log-detail">
        <div
          v-for="field in fields"
          :key="field.key"
          class="flex flex-col gap-1"
          :class="field.key === 'request_query_params' || field.key === 'request_path' ? 'sm:col-span-2' : ''"
        >
          <dt class="text-xs text-muted">{{ field.label }}</dt>
          <dd
            class="break-all text-sm text-highlighted"
            :class="field.key.includes('request') ? 'font-mono text-xs' : ''"
            :data-testid="`operation-log-detail-${field.key}`"
          >
            {{ displayValue(field.value) }}
          </dd>
        </div>
      </dl>
    </template>
    <template #footer>
      <div class="flex w-full justify-end">
        <UButton
          color="neutral"
          variant="outline"
          :label="t('operationLogs.actions.close')"
          @click="open = false"
        />
      </div>
    </template>
  </UModal>
</template>
