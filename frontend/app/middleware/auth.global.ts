const PUBLIC_PATHS = new Set(['/login', '/signup', '/recover-password'])
const RESET_PASSWORD_PATH = '/reset-password'
const SUPERUSER_PATHS = new Set(['/admin'])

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

  if (SUPERUSER_PATHS.has(path) && !user.is_superuser) {
    return navigateTo('/')
  }
})
