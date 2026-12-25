import { hasPermissionCode, PERMISSIONS } from '~/utils/permissions'

const PUBLIC_PATHS = new Set(['/login', '/signup', '/recover-password'])
const RESET_PASSWORD_PATH = '/reset-password'

// 路由级权限门槛使用精确权限码；页面内按钮仍由 usePermission() 控制
const ROUTE_PERMISSIONS: Record<string, string> = {
  '/admin': PERMISSIONS.SYSTEM_USER_READ,
  '/system/roles': PERMISSIONS.SYSTEM_ROLE_READ,
  '/system/permissions': PERMISSIONS.SYSTEM_PERMISSION_READ,
}

function normalizePath(path: string): string {
  if (path.length > 1 && path.endsWith('/')) {
    return path.replace(/\/+$/, '') || '/'
  }
  return path
}

export default defineNuxtRouteMiddleware(async (to) => {
  // The catch-all 404 page stays public; show it instead of redirecting to login.
  if (to.name === 'slug') {
    return
  }

  const auth = useAuthStore()
  auth.restore()

  const path = normalizePath(to.path)
  const user = auth.token ? await auth.ensureUser() : null

  if (path === RESET_PASSWORD_PATH) {
    if (user) {
      return navigateTo('/')
    }
    if (!to.query.token) {
      return navigateTo('/login')
    }
    return
  }

  if (PUBLIC_PATHS.has(path)) {
    return user ? navigateTo('/') : undefined
  }

  if (!user) {
    return navigateTo('/login')
  }

  const requiredPermission = ROUTE_PERMISSIONS[path]
  if (requiredPermission && !hasPermissionCode(user.permissions, requiredPermission)) {
    return navigateTo('/')
  }
})
