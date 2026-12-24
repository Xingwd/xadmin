<script setup lang="ts">
import { z } from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import { accountErrorKey } from '~/utils/account-error'

const { t } = useI18n()
const auth = useAuthStore()
const toast = useToast()

const schema = z
  .object({
    currentPassword: z
      .string()
      .min(1, { message: t('auth.validation.passwordRequired') })
      .min(8, { message: t('auth.validation.passwordMin') }),
    newPassword: z
      .string()
      .min(1, { message: t('auth.validation.passwordRequired') })
      .min(8, { message: t('auth.validation.passwordMin') }),
    confirmPassword: z
      .string()
      .min(1, { message: t('auth.validation.confirmRequired') }),
  })
  .refine((data) => data.newPassword === data.confirmPassword, {
    message: t('auth.validation.passwordMismatch'),
    path: ['confirmPassword'],
  })

type FormState = z.input<typeof schema>

const state = reactive<FormState>({
  currentPassword: '',
  newPassword: '',
  confirmPassword: '',
})
const saving = ref(false)

async function onSubmit(event: FormSubmitEvent<z.output<typeof schema>>) {
  if (saving.value) return
  saving.value = true
  try {
    await auth.updatePassword(event.data.currentPassword, event.data.newPassword)
    toast.add({ title: t('settings.password.success'), color: 'success' })
    state.currentPassword = ''
    state.newPassword = ''
    state.confirmPassword = ''
  } catch (error) {
    toast.add({ title: t(accountErrorKey(error)), color: 'error' })
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="max-w-md pt-4">
    <h2 class="pb-4 text-lg font-semibold text-highlighted">
      {{ t('settings.password.heading') }}
    </h2>

    <UForm :schema="schema" :state="state" class="flex flex-col gap-4" @submit="onSubmit">
      <UFormField :label="t('settings.password.current')" name="currentPassword">
        <UInput
          v-model="state.currentPassword"
          data-testid="current-password-input"
          type="password"
          class="w-full"
          placeholder="••••••••"
          autocomplete="current-password"
        />
      </UFormField>

      <UFormField :label="t('settings.password.new')" name="newPassword">
        <UInput
          v-model="state.newPassword"
          data-testid="new-password-input"
          type="password"
          class="w-full"
          placeholder="••••••••"
          autocomplete="new-password"
        />
      </UFormField>

      <UFormField :label="t('settings.password.confirm')" name="confirmPassword">
        <UInput
          v-model="state.confirmPassword"
          data-testid="confirm-password-input"
          type="password"
          class="w-full"
          placeholder="••••••••"
          autocomplete="new-password"
        />
      </UFormField>

      <UButton
        type="submit"
        :loading="saving"
        :label="t('settings.password.submit')"
        class="self-start"
      />
    </UForm>
  </div>
</template>
