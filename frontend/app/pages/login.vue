<script setup lang="ts">
import { z } from 'zod'
import type { BodyLoginLoginAccessToken } from '~/client'
import { LoginService } from '~/client'
import { ApiError } from '~/utils/api-error'
import { clearSession } from '~/utils/auth'
import { safeRedirect } from '~/utils/session'
import { setToken } from '~/utils/token'

definePageMeta({ layout: false })

const { t, locale, locales, setLocale } = useI18n()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const userStore = useUserStore()
const tabsStore = useTabsStore()

// OAuth2 表单端点的 username 字段承载邮箱；表单状态直接复用生成的请求类型。
const form = reactive<Pick<BodyLoginLoginAccessToken, 'username' | 'password'>>({
  username: '',
  password: '',
})
const submitting = ref(false)
const errorMessage = ref('')

const schema = computed(() => z.object({
  username: z.string().min(1, t('login.emailRequired')).email(t('login.emailInvalid')),
  password: z.string().min(1, t('login.passwordRequired')),
}))

function mapLoginError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.detail === 'Inactive user') return t('login.errors.inactiveUser')
    if (error.detail === 'Incorrect email or password') return t('login.errors.invalidCredentials')
    if (error.detail) return error.detail
  }
  return t('login.errors.failed')
}

async function onSubmit() {
  if (submitting.value) return
  submitting.value = true
  errorMessage.value = ''
  try {
    const token = await LoginService.loginAccessToken({ body: form })
    clearSession()
    setToken(token.access_token)
    userStore.reset()
    tabsStore.reset()
    await router.replace(safeRedirect(route.query.redirect) ?? '/')
  }
  catch (error) {
    const message = mapLoginError(error)
    errorMessage.value = message
    toast.add({ title: message, color: 'error', icon: 'i-lucide-circle-alert' })
  }
  finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="flex min-h-screen items-center justify-center bg-default p-6">
    <div class="absolute top-4 right-4 flex items-center gap-2">
      <UDropdownMenu
        :items="locales.map(item => ({
          label: typeof item === 'string' ? item : (item.name ?? item.code),
          onSelect: () => setLocale(typeof item === 'string' ? item : item.code),
        }))"
      >
        <UButton
          :icon="'i-lucide-globe'"
          color="neutral"
          variant="ghost"
          :aria-label="locale"
        />
      </UDropdownMenu>
    </div>

    <UCard class="w-full max-w-sm">
      <template #header>
        <div class="flex items-center gap-2">
          <UIcon
            name="i-lucide-shield-check"
            class="size-6 text-primary"
          />
          <h1 class="text-lg font-semibold text-highlighted">
            {{ t('app.name') }} · {{ t('login.title') }}
          </h1>
        </div>
      </template>

      <UForm
        :schema="schema"
        :state="form"
        class="space-y-4"
        @submit="onSubmit"
      >
        <UAlert
          v-if="errorMessage"
          color="error"
          icon="i-lucide-circle-alert"
          :title="errorMessage"
          role="alert"
          data-testid="login-error"
        />

        <UFormField
          :label="t('login.email')"
          name="username"
          required
        >
          <UInput
            v-model="form.username"
            type="email"
            autocomplete="username"
            :placeholder="t('login.emailPlaceholder')"
            class="w-full"
            data-testid="login-email"
          />
        </UFormField>

        <UFormField
          :label="t('login.password')"
          name="password"
          required
        >
          <UInput
            v-model="form.password"
            type="password"
            autocomplete="current-password"
            :placeholder="t('login.passwordPlaceholder')"
            class="w-full"
            data-testid="login-password"
          />
        </UFormField>

        <UButton
          type="submit"
          block
          :loading="submitting"
          :label="submitting ? t('login.submitting') : t('login.submit')"
          data-testid="login-submit"
        />
      </UForm>
    </UCard>
  </div>
</template>
