<script setup lang="ts">
import { z } from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import {
  UsersService,
  type UserCreate,
  type UserPublic,
  type UserUpdate,
} from '~/client'
import { accountErrorKey } from '~/utils/account-error'

const props = defineProps<{
  user: UserPublic | null
}>()

const open = defineModel<boolean>('open', { required: true })

const emit = defineEmits<{
  saved: []
}>()

const { t } = useI18n()
const toast = useToast()

const isEditing = computed(() => props.user !== null)
const saving = ref(false)

const baseFields = computed(() => ({
  email: z.email({ message: t('auth.validation.emailInvalid') }),
  fullName: z
    .string()
    .max(30, { message: t('admin.validation.fullNameMax') })
    .optional(),
  isSuperuser: z.boolean(),
  isActive: z.boolean(),
}))

const createSchema = computed(() =>
  z
    .object({
      ...baseFields.value,
      password: z
        .string()
        .min(1, { message: t('auth.validation.passwordRequired') })
        .min(8, { message: t('auth.validation.passwordMin') }),
      confirmPassword: z
        .string()
        .min(1, { message: t('auth.validation.confirmRequired') }),
    })
    .refine((data) => data.password === data.confirmPassword, {
      message: t('auth.validation.passwordMismatch'),
      path: ['confirmPassword'],
    }),
)

const editSchema = computed(() =>
  z
    .object({
      ...baseFields.value,
      password: z
        .union([z.literal(''), z.string().min(8, { message: t('auth.validation.passwordMin') })]),
      confirmPassword: z.string(),
    })
    .refine(
      (data) => !data.password || data.password === data.confirmPassword,
      {
        message: t('auth.validation.passwordMismatch'),
        path: ['confirmPassword'],
      },
    ),
)

const schema = computed(() => (isEditing.value ? editSchema.value : createSchema.value))

type FormState = z.input<typeof createSchema.value>

const state = reactive<FormState>({
  email: '',
  fullName: '',
  password: '',
  confirmPassword: '',
  isSuperuser: false,
  isActive: false,
})

watch(
  open,
  (isOpen) => {
    if (!isOpen) return
    state.email = props.user?.email ?? ''
    state.fullName = props.user?.full_name ?? ''
    state.password = ''
    state.confirmPassword = ''
    state.isSuperuser = props.user?.is_superuser ?? false
    state.isActive = props.user?.is_active ?? false
  },
  { immediate: true },
)

async function onSubmit(event: FormSubmitEvent<z.output<typeof createSchema.value>>) {
  if (saving.value) return
  saving.value = true
  try {
    const data = event.data
    if (props.user) {
      const body: UserUpdate = {
        email: data.email,
        full_name: data.fullName || null,
        is_superuser: data.isSuperuser,
        is_active: data.isActive,
      }
      if (data.password) {
        body.password = data.password
      }
      await unwrapRequest(
        UsersService.updateUser({ path: { user_id: props.user.id }, body }),
        t('admin.errors.operationFailed'),
      )
      toast.add({ title: t('admin.messages.updated'), color: 'success' })
    } else {
      const body: UserCreate = {
        email: data.email,
        full_name: data.fullName || null,
        password: data.password,
        is_superuser: data.isSuperuser,
        is_active: data.isActive,
      }
      await unwrapRequest(
        UsersService.createUser({ body }),
        t('admin.errors.operationFailed'),
      )
      toast.add({ title: t('admin.messages.created'), color: 'success' })
    }
    open.value = false
    emit('saved')
  } catch (error) {
    toast.add({ title: t(accountErrorKey(error)), color: 'error' })
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="isEditing ? t('admin.edit.title') : t('admin.create.title')"
    :description="isEditing ? t('admin.edit.description') : t('admin.create.description')"
    :dismissible="!saving"
  >
    <template #body>
      <UForm :schema="schema" :state="state" class="flex flex-col gap-4" @submit="onSubmit">
        <UFormField :label="t('admin.fields.email')" name="email" required>
          <UInput
            v-model="state.email"
            type="email"
            :placeholder="t('admin.fields.email')"
            autocomplete="off"
            class="w-full"
          />
        </UFormField>

        <UFormField :label="t('admin.fields.fullName')" name="fullName">
          <UInput
            v-model="state.fullName"
            type="text"
            :placeholder="t('admin.fields.fullName')"
            autocomplete="off"
            class="w-full"
          />
        </UFormField>

        <UFormField
          :label="t('admin.fields.password')"
          name="password"
          :required="!isEditing"
        >
          <UInput
            v-model="state.password"
            type="password"
            :placeholder="t('admin.fields.password')"
            autocomplete="new-password"
            class="w-full"
          />
        </UFormField>

        <UFormField
          :label="t('admin.fields.confirmPassword')"
          name="confirmPassword"
          :required="!isEditing"
        >
          <UInput
            v-model="state.confirmPassword"
            type="password"
            :placeholder="t('admin.fields.password')"
            autocomplete="new-password"
            class="w-full"
          />
        </UFormField>

        <UCheckbox v-model="state.isSuperuser" :label="t('admin.fields.isSuperuser')" />
        <UCheckbox v-model="state.isActive" :label="t('admin.fields.isActive')" />

        <div class="flex justify-end gap-2">
          <UButton
            color="neutral"
            variant="outline"
            :disabled="saving"
            :label="t('admin.actions.cancel')"
            @click="open = false"
          />
          <UButton
            type="submit"
            :loading="saving"
            :label="t('admin.actions.save')"
          />
        </div>
      </UForm>
    </template>
  </UModal>
</template>
