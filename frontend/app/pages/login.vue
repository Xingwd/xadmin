<script setup lang="ts">
import { z } from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'

definePageMeta({ layout: false })

const { t } = useI18n()
const auth = useAuthStore()

const schema = z.object({
  identifier: z
    .string()
    .min(1, { message: t('auth.validation.identifierRequired') }),
  password: z
    .string()
    .min(1, { message: t('auth.validation.passwordRequired') })
    .min(8, { message: t('auth.validation.passwordMin') }),
})

const state = reactive({
  identifier: '',
  password: '',
})

const formError = ref<string | null>(null)
const loading = ref(false)

async function onSubmit(event: FormSubmitEvent<z.output<typeof schema>>) {
  if (loading.value) return
  loading.value = true
  formError.value = null
  try {
    await auth.login(event.data.identifier, event.data.password)
    await navigateTo('/')
  } catch (error) {
    formError.value = t(authErrorKey(error))
  } finally {
    loading.value = false
  }
}

useSeoMeta({ title: () => `${t('auth.login.title')} - ${t('app.title')}` })
</script>

<template>
  <AuthLayout>
    <div class="space-y-1 text-center">
      <h1 class="text-xl font-semibold">{{ t('auth.login.title') }}</h1>
      <p class="text-sm text-muted">{{ t('auth.login.description') }}</p>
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
      <UFormField :label="t('auth.login.identifier')" name="identifier">
        <UInput
          v-model="state.identifier"
          data-testid="email-input"
          type="text"
          class="w-full"
          :placeholder="t('auth.login.identifierPlaceholder')"
          autocomplete="username"
        />
      </UFormField>

      <UFormField name="password">
        <template #label>
          <div class="flex w-full items-center justify-between">
            <span>{{ t('auth.login.password') }}</span>
            <ULink
              to="/recover-password"
              class="text-xs font-normal underline-offset-4 hover:underline"
            >
              {{ t('auth.login.forgotPassword') }}
            </ULink>
          </div>
        </template>
        <UInput
          v-model="state.password"
          data-testid="password-input"
          type="password"
          class="w-full"
          :placeholder="t('auth.login.passwordPlaceholder')"
          autocomplete="current-password"
        />
      </UFormField>

      <UButton
        type="submit"
        block
        :loading="loading"
        :label="t('auth.login.submit')"
      />
    </UForm>

    <div class="text-center text-sm text-muted">
      {{ t('auth.login.noAccount') }}
      <ULink
        to="/signup"
        class="font-medium text-primary underline-offset-4 hover:underline"
      >
        {{ t('auth.login.signUpLink') }}
      </ULink>
    </div>
  </AuthLayout>
</template>
