import { useTabsStore } from '~/stores/tabs'
import { useUserStore } from '~/stores/user'

/** 清空本地会话：令牌 cookie、用户 bootstrap 数据与标签页。 */
export function clearSession(): void {
  clearToken()
  useUserStore().reset()
  useTabsStore().reset()
}

/** 统一切换到登录页，保留来源路径供登录后回跳。 */
export function redirectToLogin(currentPath: string): void {
  const router = useRouter()
  const route = router.currentRoute.value
  if (route.path === '/login') return
  const query = currentPath && currentPath !== '/' ? { redirect: currentPath } : {}
  void router.push({ path: '/login', query })
}
