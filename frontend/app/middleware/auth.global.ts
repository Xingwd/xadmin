import { clearSession } from '~/utils/auth'
import { resolveHomePath } from '~/utils/menus'
import { safeRedirect } from '~/utils/session'
import { getToken } from '~/utils/token'
import { useUserStore } from '~/stores/user'

export default defineNuxtRouteMiddleware(async (to) => {
  const userStore = useUserStore()
  const hasToken = Boolean(getToken())
  // 同源静态托管下目录页可能带尾斜杠（如 /login/）。
  const path = to.path.replace(/\/+$/, '') || '/'

  if (path === '/login') {
    if (!hasToken) {
      if (to.path !== '/login') return navigateTo({ path: '/login', query: to.query }, { replace: true })
      return
    }
    try {
      await userStore.fetchMe()
    }
    catch {
      clearSession()
      return
    }
    const target = safeRedirect(to.query.redirect) ?? resolveHomePath(userStore.menus)
    return navigateTo(target, { replace: true })
  }

  if (!hasToken) {
    const query = to.fullPath && to.fullPath !== '/' ? { redirect: to.fullPath } : {}
    return navigateTo({ path: '/login', query })
  }

  if (!userStore.loaded) {
    try {
      await userStore.fetchMe()
    }
    catch {
      // 令牌失效或用户不可用：清空本地会话后回登录页，保留来源路径。
      clearSession()
      const query = to.fullPath && to.fullPath !== '/' ? { redirect: to.fullPath } : {}
      return navigateTo({ path: '/login', query })
    }
  }

  if (path === '/') {
    return navigateTo(resolveHomePath(userStore.menus), { replace: true })
  }
})
