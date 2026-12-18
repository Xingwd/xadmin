<script setup lang="ts">
import { z } from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type { RolePublic, UserCreate, UserPublic, UserUpdate } from '~/client'
import { RolesService, UsersService } from '~/client'
import { getApiErrorMessage } from '~/utils/session'

interface UserFormState {
  email: string
  password: string
  full_name: string
  is_active: boolean
  is_superuser: boolean
  role_ids: string[]
}

interface RoleOption {
  id: string
  label: string
  code: string
}

const props = defineProps<{
  open: boolean
  user: UserPublic | null
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  'saved': []
}>()

const { t } = useI18n()
const toast = useToast()
const { can } = usePermission()

const formRef = useTemplateRef('formRef')
const formId = 'user-form'

const state = reactive<UserFormState>({
  email: '',
  password: '',
  full_name: '',
  is_active: true,
  is_superuser: false,
  role_ids: [],
})

const submitting = ref(false)

// #45：候选一次全量加载；pending 时 USelectMenu 显示 loading 并禁用；
// error 时字段下方显示 UAlert + 重试，且不清空已有角色 id。
const {
  data: roles,
  status: rolesStatus,
  error: rolesError,
  refresh: refreshRoles,
} = useAsyncData(
  'system-users:form-roles',
  async () => (await RolesService.readRoles({ query: { skip: 0, limit: 200 } })).data,
  { immediate: false, default: () => [] as RolePublic[] },
)

const rolesPending = computed(() => rolesStatus.value === 'pending')
const rolesErrorMessage = computed(() =>
  rolesStatus.value === 'error'
    ? getApiErrorMessage(rolesError.value) || t('system.users.toast.rolesLoadFailed')
    : '',
)

const isEdit = computed(() => props.user !== null)
const canSave = computed(() =>
  isEdit.value ? can('system:user:update') : can('system:user:create'),
)

const createSchema = computed(() => z.object({
  email: z.string()
    .min(1, t('system.users.form.emailRequired'))
    .pipe(z.email(t('system.users.form.emailInvalid'))),
  password: z.string()
    .min(1, t('system.users.form.passwordRequired'))
    .pipe(z.string()
      .min(8, t('system.users.form.passwordLength'))
      .max(40, t('system.users.form.passwordLength'))),
  full_name: z.string().max(255, t('system.users.form.fullNameMax')),
  is_active: z.boolean(),
  is_superuser: z.boolean(),
  role_ids: z.array(z.string()),
}))

const editSchema = computed(() => z.object({
  email: z.string()
    .min(1, t('system.users.form.emailRequired'))
    .pipe(z.email(t('system.users.form.emailInvalid'))),
  password: z.string().refine(
    value => value === '' || (value.length >= 8 && value.length <= 40),
    t('system.users.form.passwordLength'),
  ),
  full_name: z.string().max(255, t('system.users.form.fullNameMax')),
  is_active: z.boolean(),
  is_superuser: z.boolean(),
  role_ids: z.array(z.string()),
}))

const schema = computed(() => (isEdit.value ? editSchema.value : createSchema.value))

// 加载到的角色 + 当前用户已有角色合并去重，保证回显为名称且加载失败时不清空已有项。
const roleOptions = computed<RoleOption[]>(() => {
  const merged = new Map<string, RoleOption>()
  for (const role of props.user?.roles ?? []) {
    merged.set(role.id, { id: role.id, label: role.name, code: role.code })
  }
  for (const role of roles.value) {
    merged.set(role.id, { id: role.id, label: role.name, code: role.code })
  }
  return [...merged.values()]
})

const open = computed({
  get: () => props.open,
  set: (value: boolean) => emit('update:open', value),
})

const modalTitle = computed(() =>
  isEdit.value ? t('system.users.form.editTitle') : t('system.users.form.addTitle'),
)

function resetState() {
  const user = props.user
  state.email = user?.email ?? ''
  state.password = ''
  state.full_name = user?.full_name ?? ''
  state.is_active = user?.is_active ?? true
  state.is_superuser = user?.is_superuser ?? false
  state.role_ids = (user?.roles ?? []).map(role => role.id)
}

watch(() => props.open, async (isOpen) => {
  if (!isOpen) return
  resetState()
  await nextTick()
  formRef.value?.clear()
  void refreshRoles()
})

async function onSubmit(event: FormSubmitEvent<UserFormState>) {
  if (submitting.value || !canSave.value) return
  submitting.value = true
  const data = event.data
  const fullName = data.full_name.trim() || null
  const roleIds = [...data.role_ids]
  const editing = props.user
  try {
    let userId: string
    if (editing) {
      const body: UserUpdate = {
        email: data.email,
        full_name: fullName,
        is_active: data.is_active,
        is_superuser: data.is_superuser,
      }
      if (data.password) body.password = data.password
      const updated = await UsersService.updateUser({ path: { id: editing.id }, body })
      userId = updated.id
    }
    else {
      const body: UserCreate = {
        email: data.email,
        password: data.password,
        full_name: fullName,
        is_active: data.is_active,
        is_superuser: data.is_superuser,
      }
      const created = await UsersService.createUser({ body })
      userId = created.id
    }

    // 第二次调用失败：关闭弹窗、刷新列表并明确提示，避免重复保存撞 409。
    try {
      await UsersService.replaceUserRoles({
        path: { id: userId },
        body: { role_ids: roleIds },
      })
    }
    catch {
      toast.add({
        title: t(editing
          ? 'system.users.toast.updateRolesFailed'
          : 'system.users.toast.createRolesFailed'),
        color: 'error',
        icon: 'i-lucide-circle-alert',
      })
      emit('saved')
      open.value = false
      return
    }
    toast.add({
      title: t(editing ? 'system.users.toast.updated' : 'system.users.toast.created'),
      color: 'success',
      icon: 'i-lucide-circle-check',
    })
    emit('saved')
    open.value = false
  }
  catch (error) {
    const message = getApiErrorMessage(error)
    toast.add({
      title: t('system.users.toast.saveFailed', { message }),
      color: 'error',
      icon: 'i-lucide-circle-alert',
    })
  }
  finally {
    submitting.value = false
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="modalTitle"
    :dismissible="!submitting"
  >
    <template #body>
      <UForm
        :id="formId"
        ref="formRef"
        :schema="schema"
        :state="state"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UFormField
          :label="t('system.users.form.email')"
          name="email"
          required
        >
          <UInput
            v-model="state.email"
            type="email"
            autocomplete="off"
            :placeholder="t('system.users.form.emailPlaceholder')"
            class="w-full"
          />
        </UFormField>

        <UFormField
          :label="t('system.users.form.password')"
          name="password"
          :required="!isEdit"
        >
          <UInput
            v-model="state.password"
            type="password"
            autocomplete="new-password"
            :placeholder="isEdit
              ? t('system.users.form.passwordEditPlaceholder')
              : t('system.users.form.passwordCreatePlaceholder')"
            class="w-full"
          />
        </UFormField>

        <UFormField
          :label="t('system.users.form.fullName')"
          name="full_name"
        >
          <UInput
            v-model="state.full_name"
            :placeholder="t('system.users.form.fullNamePlaceholder')"
            class="w-full"
          />
        </UFormField>

        <div class="flex items-center gap-6">
          <UFormField
            :label="t('system.users.form.isActive')"
            name="is_active"
          >
            <USwitch
              v-model="state.is_active"
            />
          </UFormField>
          <UFormField
            :label="t('system.users.form.isSuperuser')"
            name="is_superuser"
          >
            <USwitch
              v-model="state.is_superuser"
            />
          </UFormField>
        </div>

        <UFormField
          :label="t('system.users.form.roles')"
          name="role_ids"
        >
          <USelectMenu
            v-model="state.role_ids"
            :items="roleOptions"
            multiple
            clear
            value-key="id"
            label-key="label"
            :filter-fields="['label', 'code']"
            :loading="rolesPending"
            :disabled="rolesPending"
            :placeholder="rolesPending
              ? t('system.users.form.rolesLoading')
              : t('system.users.form.rolesPlaceholder')"
            class="w-full"
            data-testid="user-form-roles"
          />
          <div
            v-if="rolesErrorMessage"
            class="mt-2"
          >
            <UAlert
              color="error"
              variant="subtle"
              icon="i-lucide-circle-alert"
              :title="t('system.users.form.rolesLoadFailed')"
              :description="rolesErrorMessage"
            >
              <template #actions>
                <UButton
                  color="error"
                  variant="outline"
                  size="xs"
                  :label="t('system.users.form.rolesRetry')"
                  @click="refreshRoles()"
                />
              </template>
            </UAlert>
          </div>
        </UFormField>
      </UForm>
    </template>

    <template #footer>
      <div class="flex w-full justify-end gap-2">
        <UButton
          color="neutral"
          variant="outline"
          :label="t('common.cancel')"
          :disabled="submitting"
          @click="open = false"
        />
        <UButton
          v-if="canSave"
          type="submit"
          :form="formId"
          :loading="submitting"
          :label="submitting ? t('common.saving') : t('common.save')"
        />
      </div>
    </template>
  </UModal>
</template>
