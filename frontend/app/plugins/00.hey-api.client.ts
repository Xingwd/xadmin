import { client } from '~/client/client.gen'
import { clearSession, redirectToLogin } from '~/utils/auth'
import { ApiError } from '~/utils/api-error'
import { getToken } from '~/utils/token'

type I18nComposer = { t: (key: string) => string }

export default defineNuxtPlugin(() => {
  const config = useRuntimeConfig()
  const router = useRouter()
  const nuxtApp = useNuxtApp()

  client.setConfig({
    baseUrl: String(config.public.apiBase ?? ''),
    // token 只在声明了 security 的接口上附加
    auth: () => getToken() ?? '',
  })

  function translate(key: string): string {
    // 插件里不在组件 setup 内，不能用 useI18n()；从 nuxtApp.$i18n 取当前 composer。
    const i18n = nuxtApp.$i18n as unknown as I18nComposer | undefined
    return i18n?.t(key) ?? key
  }

  function showToast(title: string) {
    nuxtApp.runWithContext(() => {
      const toast = useToast()
      toast.add({ title, color: 'error', icon: 'i-lucide-circle-alert' })
    })
  }

  // 401/403 必须走 response 拦截器：throwOnError 抛出的是响应体，没有 status。
  client.interceptors.response.use(async (response) => {
    if (response.status === 401) {
      const route = router.currentRoute.value
      if (route.path !== '/login') {
        clearSession()
        showToast(translate('errors.unauthorized'))
        redirectToLogin(route.fullPath)
      }
    }
    else if (response.status === 403) {
      showToast(translate('errors.forbidden'))
    }
    return response
  })

  client.interceptors.error.use((error, response) => {
    return new ApiError(error, response?.status)
  })
})
