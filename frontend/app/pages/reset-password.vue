<script setup lang="ts">
import { z } from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'

definePageMeta({ layout: false })

const { t } = useI18n()
const auth = useAuthStore()
const route = useRoute()
const toast = useToast()

const schema = z
  .object({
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

const state = reactive({
  newPassword: '',
  confirmPassword: '',
})

const formError = ref<string | null>(null)
const loading = ref(false)

const token = computed(() => {
  const value = route.query.token
  return typeof value === 'string' ? value : ''
})

async function onSubmit(event: FormSubmitEvent<z.output<typeof schema>>) {
  if (loading.value) return
  loading.value = true
  formError.value = null
  try {
    await auth.resetPassword(event.data.newPassword, token.value)
    toast.add({
      title: t('auth.messages.passwordUpdated'),
      color: 'success',
    })
    await navigateTo('/login')
  } catch (error) {
    formError.value = t(authErrorKey(error))
  } finally {
    loading.value = false
  }
}

useSeoMeta({ title: () => `${t('auth.reset.title')} - ${t('app.title')}` })
</script>

<template>
  <AuthLayout>
    <div class="space-y-1 text-center">
      <h1 class="text-xl font-semibold">{{ t('auth.reset.title') }}</h1>
      <p class="text-sm text-muted">{{ t('auth.reset.description') }}</p>
    </div>

    <UAlert
      v-if="formError"
      color="error"
      variant="subtle"
      icon="i-lucide-circle-alert"
    >
      <template #description>
        <span data-testid="form-error">{{ formError }}</span>
      </template>
    </UAlert>

    <UForm
      :schema="schema"
      :state="state"
      class="space-y-4"
      @submit="onSubmit"
    >
      <UFormField :label="t('auth.reset.newPassword')" name="newPassword">
        <UInput
          v-model="state.newPassword"
          data-testid="new-password-input"
          type="password"
          class="w-full"
          :placeholder="t('auth.reset.newPasswordPlaceholder')"
          autocomplete="new-password"
        />
      </UFormField>

      <UFormField
        :label="t('auth.reset.confirmPassword')"
        name="confirmPassword"
      >
        <UInput
          v-model="state.confirmPassword"
          data-testid="confirm-password-input"
          type="password"
          class="w-full"
          :placeholder="t('auth.reset.confirmPasswordPlaceholder')"
          autocomplete="new-password"
        />
      </UFormField>

      <UButton
        type="submit"
        block
        :loading="loading"
        :label="t('auth.reset.submit')"
      />
    </UForm>
  </AuthLayout>
</template>
