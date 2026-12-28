import type { NavigationMenuItem } from '@nuxt/ui'
import type { ResolvedMenuRoute } from '~/utils/menus'

/**
 * Menu-driven navigation derived from the authenticated user's visible menu
 * tree (`/users/me`). Menus are already filtered by the backend, so the
 * frontend never re-checks permissions for navigation.
 */
export function useMenus() {
  const auth = useAuthStore()
  const route = useRoute()

  const menus = computed(() => auth.user?.menus ?? [])
  const navItems = computed<NavigationMenuItem[]>(() => buildNavigationItems(menus.value))
  const currentRoute = computed<ResolvedMenuRoute | null>(() =>
    findMenuRoute(menus.value, route.path),
  )
  const currentMenu = computed(() => currentRoute.value?.menu ?? null)

  function pathForCode(code: string): string | null {
    return findMenuRouteByCode(menus.value, code)?.path ?? null
  }

  return { menus, navItems, currentRoute, currentMenu, pathForCode }
}
