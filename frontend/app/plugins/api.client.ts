import { client } from '~/client/client.gen'
import { getApiErrorDetail } from '~/utils/api-error'
import { INVALID_CREDENTIALS_DETAIL } from '~/utils/auth-error'

export default defineNuxtPlugin({
  name: 'api-client',
  dependsOn: ['pinia'],
  setup(nuxtApp) {
    const config = useRuntimeConfig()
    const auth = useAuthStore(nuxtApp.$pinia)

    auth.restore()

    client.setConfig({
      baseUrl: config.public.apiBase,
      auth: () => auth.token ?? undefined,
    })

    client.interceptors.error.use((error, response) => {
      const status = response?.status
      const isInvalidSession =
        status === 401 ||
        (status === 403 &&
          getApiErrorDetail(error) === INVALID_CREDENTIALS_DETAIL)

      if (isInvalidSession && auth.token) {
        auth.clearSession()
        void nuxtApp.runWithContext(async () => {
          try {
            await navigateTo('/login')
          } catch {
            // Navigation can fail when a middleware redirect is already in flight.
          }
        })
      }

      return error
    })
  },
})
