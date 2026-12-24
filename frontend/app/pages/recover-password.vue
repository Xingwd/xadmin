<script setup lang="ts">
import { z } from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'

definePageMeta({ layout: false })

const { t } = useI18n()
const auth = useAuthStore()
const toast = useToast()

const schema = z.object({
  email: z.email({ message: t('auth.validation.emailInvalid') }),
})

const state = reactive({
  email: '',
})

const formError = ref<string | null>(null)
const loading = ref(false)

async function onSubmit(event: FormSubmitEvent<z.output<typeof schema>>) {
  if (loading.value) return
  loading.value = true
  formError.value = null
  try {
    await auth.recoverPassword(event.data.email)
    toast.add({
      title: t('auth.messages.recoverySent'),
      color: 'success',
    })
    state.email = ''
  } catch (error) {
    formError.value = t(authErrorKey(error))
  } finally {
    loading.value = false
  }
}

useSeoMeta({ title: () => `${t('auth.recover.title')} - ${t('app.title')}` })
</script>

<template>
  <AuthLayout>
    <div class="space-y-1 text-center">
      <h1 class="text-xl font-semibold">{{ t('auth.recover.title') }}</h1>
      <p class="text-sm text-muted">{{ t('auth.recover.description') }}</p>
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
      <UFormField :label="t('auth.recover.email')" name="email">
        <UInput
          v-model="state.email"
          data-testid="email-input"
          type="email"
          class="w-full"
          :placeholder="t('auth.recover.emailPlaceholder')"
          autocomplete="email"
        />
      </UFormField>

      <UButton
        type="submit"
        block
        :loading="loading"
        :label="t('auth.recover.submit')"
      />
    </UForm>

    <div class="text-center text-sm text-muted">
      {{ t('auth.recover.rememberPassword') }}
      <ULink
        to="/login"
        class="font-medium text-primary underline-offset-4 hover:underline"
      >
        {{ t('auth.recover.logInLink') }}
      </ULink>
    </div>
  </AuthLayout>
</template>
