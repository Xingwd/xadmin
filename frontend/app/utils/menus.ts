import type { NavigationMenuItem } from '@nuxt/ui'
import type { MenuTreePublic, UserMenuTreePublic } from '~/client'

export type MenuNode = MenuTreePublic | UserMenuTreePublic

export type ResolvedMenuRoute = {
  /** Internal router path for tab and iframe menus. */
  path: string
  /** Route name, always the stable menu code. */
  name: string
  kind: 'tab' | 'iframe' | 'link'
  /** Logical component name for tab menus. */
  componentKey: string | null
  /** External URL for iframe and link menus. */
  url: string | null
  menu: MenuNode
}

export function normalizeMenuPath(path: string): string {
  if (path.length > 1 && path.endsWith('/')) {
    return path.replace(/\/+$/, '') || '/'
  }
  return path
}

/** Menu paths are stored without a leading slash (e.g. `system/users`). */
export function resolveMenuPath(path: string | null | undefined, fallback = ''): string {
  const raw = (path ?? '').trim() || fallback
  if (!raw) return '/'
  return raw.startsWith('/') ? normalizeMenuPath(raw) : `/${raw}`
}

export function isMenuDirectory(menu: MenuNode): boolean {
  return !menu.menu_item_type
}

/**
 * Flatten the visible menu tree into leaf routes. Directories are containers
 * only; tab and iframe menus produce internal routes, while link menus point
 * at an external URL and register no route.
 */
export function flattenMenuRoutes(menus: MenuNode[]): ResolvedMenuRoute[] {
  const routes: ResolvedMenuRoute[] = []
  for (const menu of menus) {
    if (isMenuDirectory(menu)) {
      routes.push(...flattenMenuRoutes(menu.children ?? []))
      continue
    }
    const defaultPath = menu.code.replaceAll('.', '/')
    if (menu.menu_item_type === 'tab') {
      routes.push({
        path: resolveMenuPath(menu.path, defaultPath),
        name: menu.code,
        kind: 'tab',
        componentKey: menu.component || menu.code,
        url: null,
        menu,
      })
      continue
    }
    if (menu.menu_item_type === 'iframe') {
      routes.push({
        path: resolveMenuPath(menu.path, defaultPath),
        name: menu.code,
        kind: 'iframe',
        componentKey: null,
        url: menu.url ?? null,
        menu,
      })
      continue
    }
    if (menu.url) {
      routes.push({
        path: menu.url,
        name: menu.code,
        kind: 'link',
        componentKey: null,
        url: menu.url,
        menu,
      })
    }
  }
  return routes
}

export function findMenuRoute(menus: MenuNode[], path: string): ResolvedMenuRoute | null {
  const normalized = normalizeMenuPath(path)
  return (
    flattenMenuRoutes(menus).find(
      (route) => route.kind !== 'link' && normalizeMenuPath(route.path) === normalized,
    ) ?? null
  )
}

export function findMenuRouteByCode(
  menus: MenuNode[],
  code: string,
): ResolvedMenuRoute | null {
  return flattenMenuRoutes(menus).find((route) => route.name === code) ?? null
}

/** Convert the server menu tree into UNavigationMenu items for the sidebar. */
export function buildNavigationItems(menus: MenuNode[]): NavigationMenuItem[] {
  const items: NavigationMenuItem[] = []
  for (const menu of menus) {
    if (isMenuDirectory(menu)) {
      const children = buildNavigationItems(menu.children ?? [])
      if (children.length === 0) continue
      items.push({
        label: menu.title,
        icon: menu.icon ?? undefined,
        defaultOpen: true,
        children,
      })
      continue
    }
    const defaultPath = menu.code.replaceAll('.', '/')
    if (menu.menu_item_type === 'tab' || menu.menu_item_type === 'iframe') {
      const to = resolveMenuPath(menu.path, defaultPath)
      items.push({
        label: menu.title,
        icon: menu.icon ?? undefined,
        to,
        exact: to === '/',
      })
      continue
    }
    if (menu.url) {
      items.push({
        label: menu.title,
        icon: menu.icon ?? undefined,
        to: menu.url,
        target: '_blank',
        external: true,
      })
    }
  }
  return items
}

/** Flatten the menu tree into indented options for the parent selector. */
export function flattenMenuOptions(
  menus: MenuTreePublic[],
  depth = 0,
  excludeIds: Set<string> = new Set(),
): { label: string; value: string }[] {
  const options: { label: string; value: string }[] = []
  for (const menu of menus) {
    if (excludeIds.has(menu.id)) continue
    options.push({
      label: `${'\u3000'.repeat(depth)}${menu.title} (${menu.code})`,
      value: menu.id,
    })
    if (menu.children?.length) {
      options.push(...flattenMenuOptions(menu.children, depth + 1, excludeIds))
    }
  }
  return options
}

/** Collect the ids of a menu and all its descendants (for cycle-safe parent options). */
export function collectMenuIds(
  menus: MenuTreePublic[],
  excludeId?: string,
): Set<string> {
  const ids = new Set<string>()
  const walk = (nodes: MenuTreePublic[]) => {
    for (const node of nodes) {
      if (node.id === excludeId) {
        collectSubtreeIds(node, ids)
        continue
      }
      walk(node.children ?? [])
    }
  }
  walk(menus)
  return ids
}

function collectSubtreeIds(node: MenuTreePublic, ids: Set<string>) {
  ids.add(node.id)
  for (const child of node.children ?? []) {
    collectSubtreeIds(child, ids)
  }
}
