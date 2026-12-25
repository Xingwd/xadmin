<script setup lang="ts">
import { z } from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import {
  PermissionsService,
  RolesService,
  type PermissionOption,
  type RoleCreate,
  type RolePublic,
  type RoleUpdate,
} from '~/client'
import { getApiErrorDetail } from '~/utils/api-error'

const props = defineProps<{
  role: RolePublic | null
}>()

const open = defineModel<boolean>('open', { required: true })

const emit = defineEmits<{
  saved: []
}>()

const { t } = useI18n()
const toast = useToast()

const isEditing = computed(() => props.role !== null)
const saving = ref(false)

const catalogLoading = ref(false)
const catalogError = ref(false)
const permissionOptions = ref<PermissionOption[]>([])
const selectedPermissionIds = ref<string[]>([])
const catalogLoaded = ref(false)

const schema = computed(() =>
  z.object({
    name: z.string().min(1, { message: t('roles.validation.nameRequired') }),
    code: z.string().min(1, { message: t('roles.validation.codeRequired') }),
    description: z.string().optional(),
    status: z.enum(['enabled', 'disabled']),
    sort: z.number().int(),
  }),
)

type FormState = {
  name: string
  code: string
  description: string
  status: 'enabled' | 'disabled'
  sort: number
}

const state = reactive<FormState>({
  name: '',
  code: '',
  description: '',
  status: 'enabled',
  sort: 0,
})

const statusItems = computed(() => [
  { label: t('roles.status.enabled'), value: 'enabled' },
  { label: t('roles.status.disabled'), value: 'disabled' },
])

async function loadPermissionCatalog() {
  catalogLoading.value = true
  catalogError.value = false
  try {
    const result = await PermissionsService.readPermissionOptions()
    if (!result.response?.ok || !result.data) {
      throw result.error ?? new Error('Failed to load permission catalog')
    }
    permissionOptions.value = result.data
    catalogLoaded.value = true
  } catch {
    catalogError.value = true
    catalogLoaded.value = false
    permissionOptions.value = []
  } finally {
    catalogLoading.value = false
  }
}

function resetForm() {
  state.name = props.role?.name ?? ''
  state.code = props.role?.code ?? ''
  state.description = props.role?.description ?? ''
  state.status = props.role?.status ?? 'enabled'
  state.sort = props.role?.sort ?? 0
  selectedPermissionIds.value = (props.role?.permissions ?? []).map((item) => item.id)
}

watch(
  open,
  (isOpen) => {
    if (!isOpen) return
    resetForm()
    catalogLoaded.value = false
    catalogError.value = false
    void loadPermissionCatalog()
  },
  { immediate: true },
)

async function onSubmit(event: FormSubmitEvent<{ name: string; code: string; description?: string; status: 'enabled' | 'disabled'; sort: number }>) {
  // 权限目录 pending 时禁止保存，避免在目录未知的情况下提交
  if (saving.value || catalogLoading.value) return
  saving.value = true
  try {
    const data = event.data
    const body: RoleCreate = {
      name: data.name,
      code: data.code,
      description: data.description || null,
      status: data.status,
      sort: data.sort,
    }
    const role = props.role
      ? await unwrapRequest(
          RolesService.updateRole({ path: { id: props.role.id }, body: body as RoleUpdate }),
          t('roles.errors.operationFailed'),
        )
      : await unwrapRequest(
          RolesService.createRole({ body }),
          t('roles.errors.operationFailed'),
        )

    // 权限目录未成功加载时不能提交空数组，否则会把角色已有授权清空
    if (catalogLoaded.value && role) {
      await unwrapRequest(
        RolesService.replaceRolePermissions({
          path: { id: role.id },
          body: { permission_ids: selectedPermissionIds.value },
        }),
        t('roles.errors.operationFailed'),
      )
    }

    toast.add({
      title: t(isEditing.value ? 'roles.messages.updated' : 'roles.messages.created'),
      color: 'success',
    })
    open.value = false
    emit('saved')
  } catch (error) {
    toast.add({
      title: getApiErrorDetail(error) ?? t('roles.errors.operationFailed'),
      color: 'error',
    })
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="isEditing ? t('roles.edit.title') : t('roles.create.title')"
    :description="isEditing ? t('roles.edit.description') : t('roles.create.description')"
    :dismissible="!saving"
    :ui="{ content: 'sm:max-w-2xl' }"
  >
    <template #body>
      <UForm :schema="schema" :state="state" class="flex flex-col gap-4" @submit="onSubmit">
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField :label="t('roles.fields.name')" name="name" required>
            <UInput
              v-model="state.name"
              data-testid="role-name-input"
              :placeholder="t('roles.fields.name')"
              class="w-full"
            />
          </UFormField>

          <UFormField :label="t('roles.fields.code')" name="code" required>
            <UInput
              v-model="state.code"
              data-testid="role-code-input"
              :placeholder="t('roles.fields.code')"
              class="w-full"
            />
          </UFormField>
        </div>

        <UFormField :label="t('roles.fields.description')" name="description">
          <UInput
            v-model="state.description"
            data-testid="role-description-input"
            :placeholder="t('roles.fields.description')"
            class="w-full"
          />
        </UFormField>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <UFormField :label="t('roles.fields.status')" name="status">
            <USelect
              v-model="state.status"
              :items="statusItems"
              value-key="value"
              class="w-full"
            />
          </UFormField>

          <UFormField :label="t('roles.fields.sort')" name="sort">
            <UInputNumber
              v-model="state.sort"
              data-testid="role-sort-input"
              :min="0"
              class="w-full"
            />
          </UFormField>
        </div>

        <UFormField :label="t('roles.fields.permissions')" name="permissions">
          <RolesPermissionTree
            v-model="selectedPermissionIds"
            :permissions="permissionOptions"
            :loading="catalogLoading"
            :error="catalogError"
            @retry="loadPermissionCatalog"
          />
        </UFormField>

        <div class="flex justify-end gap-2">
          <UButton
            color="neutral"
            variant="outline"
            :disabled="saving"
            :label="t('roles.actions.cancel')"
            @click="open = false"
          />
          <UButton
            type="submit"
            :loading="saving"
            :disabled="catalogLoading"
            :label="t('roles.actions.save')"
            data-testid="role-save-button"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>
