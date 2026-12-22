import type { UserMenuTreePublic } from '~/client'

export interface NavItem {
  label: string
  icon?: string
  to?: string
  target?: string
  children?: NavItem[]
}

export const DEFAULT_MENU_ICON = 'i-lucide-circle'

export function normalizeMenuPath(path: string): string {
  const trimmed = path.trim().replace(/^\/+/, '').replace(/\/+$/, '')
  return trimmed ? `/${trimmed}` : '/'
}

export function isNavigableMenu(menu: UserMenuTreePublic): boolean {
  return (
    (menu.menu_item_type === 'tab' || menu.menu_item_type === 'iframe')
    && Boolean(menu.path?.trim())
  )
}

/** 按权重顺序 DFS 展平菜单树。 */
export function collectMenus(menus: UserMenuTreePublic[]): UserMenuTreePublic[] {
  const collected: UserMenuTreePublic[] = []
  const walk = (items: UserMenuTreePublic[]) => {
    for (const menu of items) {
      collected.push(menu)
      walk(menu.children ?? [])
    }
  }
  walk(menus)
  return collected
}

/** 扁平化 `path -> menu` 索引；只收录可由路由命中的 tab / iframe 菜单。 */
export function flattenMenus(menus: UserMenuTreePublic[]): Map<string, UserMenuTreePublic> {
  const index = new Map<string, UserMenuTreePublic>()
  for (const menu of collectMenus(menus)) {
    if (isNavigableMenu(menu)) {
      index.set(normalizeMenuPath(menu.path!), menu)
    }
  }
  return index
}

export function findMenuByPath(
  menus: UserMenuTreePublic[],
  path: string,
): UserMenuTreePublic | null {
  return flattenMenus(menus).get(normalizeMenuPath(path)) ?? null
}

/** 扁平化 `code -> menu` 索引，包含目录节点。 */
export function indexMenusByCode(menus: UserMenuTreePublic[]): Map<string, UserMenuTreePublic> {
  return new Map(collectMenus(menus).map(menu => [menu.code, menu]))
}

/** 首页菜单路径：优先 `home`，其次第一个可导航菜单，都没有时落到 404。 */
export function resolveHomePath(menus: UserMenuTreePublic[]): string {
  const navigable = collectMenus(menus).filter(isNavigableMenu)
  const home = navigable.find(menu => menu.code === 'home')
  const target = home ?? navigable[0]
  return target?.path ? normalizeMenuPath(target.path) : '/404'
}

/** 后端菜单树 → UNavigationMenu items。菜单已由后端按权限过滤，前端不再复算。 */
export function buildNavItems(menus: UserMenuTreePublic[]): NavItem[] {
  const items: NavItem[] = []
  for (const menu of menus) {
    const icon = menu.icon || DEFAULT_MENU_ICON
    if (menu.menu_item_type === 'link' && menu.url) {
      items.push({ label: menu.title, icon, to: menu.url, target: '_blank' })
      continue
    }
    if (isNavigableMenu(menu)) {
      items.push({ label: menu.title, icon, to: normalizeMenuPath(menu.path!) })
      continue
    }
    const children = buildNavItems(menu.children ?? [])
    if (children.length) {
      items.push({ label: menu.title, icon, children })
    }
  }
  return items
}
