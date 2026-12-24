<script setup lang="ts">
import { z } from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'

definePageMeta({ layout: false })

const { t } = useI18n()
const auth = useAuthStore()
const toast = useToast()

const schema = z
  .object({
    fullName: z.string().min(1, { message: t('auth.validation.fullNameRequired') }),
    email: z.email({ message: t('auth.validation.emailInvalid') }),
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
  })

const state = reactive({
  fullName: '',
  email: '',
  password: '',
  confirmPassword: '',
})

const formError = ref<string | null>(null)
const loading = ref(false)

async function onSubmit(event: FormSubmitEvent<z.output<typeof schema>>) {
  if (loading.value) return
  loading.value = true
  formError.value = null
  try {
    await auth.signUp({
      email: event.data.email,
      password: event.data.password,
      full_name: event.data.fullName,
    })
    toast.add({
      title: t('auth.messages.signUpSuccess'),
      color: 'success',
    })
    await navigateTo('/login')
  } catch (error) {
    formError.value = t(authErrorKey(error))
  } finally {
    loading.value = false
  }
}

useSeoMeta({ title: () => `${t('auth.signup.title')} - ${t('app.title')}` })
</script>

<template>
  <AuthLayout>
    <div class="space-y-1 text-center">
      <h1 class="text-xl font-semibold">{{ t('auth.signup.title') }}</h1>
      <p class="text-sm text-muted">{{ t('auth.signup.description') }}</p>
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
      <UFormField :label="t('auth.signup.fullName')" name="fullName">
        <UInput
          v-model="state.fullName"
          data-testid="full-name-input"
          type="text"
          class="w-full"
          :placeholder="t('auth.signup.fullNamePlaceholder')"
          autocomplete="name"
        />
      </UFormField>

      <UFormField :label="t('auth.signup.email')" name="email">
        <UInput
          v-model="state.email"
          data-testid="email-input"
          type="email"
          class="w-full"
          :placeholder="t('auth.signup.emailPlaceholder')"
          autocomplete="email"
        />
      </UFormField>

      <UFormField :label="t('auth.signup.password')" name="password">
        <UInput
          v-model="state.password"
          data-testid="password-input"
          type="password"
          class="w-full"
          :placeholder="t('auth.signup.passwordPlaceholder')"
          autocomplete="new-password"
        />
      </UFormField>

      <UFormField
        :label="t('auth.signup.confirmPassword')"
        name="confirmPassword"
      >
        <UInput
          v-model="state.confirmPassword"
          data-testid="confirm-password-input"
          type="password"
          class="w-full"
          :placeholder="t('auth.signup.confirmPasswordPlaceholder')"
          autocomplete="new-password"
        />
      </UFormField>

      <UButton
        type="submit"
        block
        :loading="loading"
        :label="t('auth.signup.submit')"
      />
    </UForm>

    <div class="text-center text-sm text-muted">
      {{ t('auth.signup.hasAccount') }}
      <ULink
        to="/login"
        class="font-medium text-primary underline-offset-4 hover:underline"
      >
        {{ t('auth.signup.logInLink') }}
      </ULink>
    </div>
  </AuthLayout>
</template>
