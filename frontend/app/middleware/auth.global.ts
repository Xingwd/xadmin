import { hasViewComponent } from '~/utils/view-registry'

function firstReachableRoute(menus: MenuNode[]): string | null {
  for (const route of flattenMenuRoutes(menus)) {
    if (route.kind === 'tab' && hasViewComponent(route.componentKey ?? '')) {
      return route.path
    }
    if (route.kind === 'iframe' && route.url) return route.path
  }
  return null
}

const PUBLIC_PATHS = new Set(['/login', '/signup', '/recover-password'])
const RESET_PASSWORD_PATH = '/reset-password'

// Menus drive routes; the catch-all page resolves the current path against the
// user's visible menu tree. Paths that look like app routes send a logged-out
// visitor to login, while an obviously unknown path keeps showing the 404 page.
const APP_ROUTE_PREFIXES = ['/items', '/system/', '/routine/']

function isLikelyAppRoute(path: string): boolean {
  return (
    path === '/' ||
    path === '/items' ||
    APP_ROUTE_PREFIXES.some((prefix) => path.startsWith(prefix))
  )
}

function normalizePath(path: string): string {
  if (path.length > 1 && path.endsWith('/')) {
    return path.replace(/\/+$/, '') || '/'
  }
  return path
}

export default defineNuxtRouteMiddleware(async (to) => {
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
    // Unknown paths stay public and show the standalone 404 page.
    if (to.name === 'slug' && !isLikelyAppRoute(path)) {
      setPageLayout(false)
      return
    }
    return navigateTo('/login')
  }

  // The catch-all route renders its own layout choice: 404 pages stand alone;
  // reachable menu pages render inside the default app shell.
  if (to.name === 'slug') {
    const match = findMenuRoute(user.menus ?? [], path)
    if (!match) {
      // The root path opens the first reachable tab menu when the dashboard is
      // not visible to this user.
      if (path === '/') {
        const first = firstReachableRoute(user.menus ?? [])
        if (first) return navigateTo(first)
        setPageLayout(false)
        return
      }
      // A path that looks like an app route but is not in the user's visible
      // menu tree is treated as not permitted.
      if (isLikelyAppRoute(path)) {
        return navigateTo('/')
      }
      setPageLayout(false)
      return
    }
    // A visible tab menu whose logical component is missing from the registry
    // falls through to 404.
    if (match.kind === 'tab' && !hasViewComponent(match.componentKey ?? '')) {
      setPageLayout(false)
    }
  }
})
