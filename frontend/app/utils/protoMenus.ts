// PROTOTYPE —— 假的「后端菜单树」。形状对齐 backend/app/models/menu.py 的 UserMenuTreePublic。
export type ProtoMenuItemType = 'tab' | 'iframe' | 'link'

export interface ProtoMenu {
  id: number
  code: string
  title: string
  path: string | null
  icon: string | null
  menu_item_type: ProtoMenuItemType | null
  url: string | null
  component: string | null
  children: ProtoMenu[]
  requires?: string
}

const FULL: ProtoMenu[] = [
  {
    id: 1,
    code: 'system',
    title: '系统管理',
    path: 'system',
    icon: 'i-lucide-settings',
    menu_item_type: null,
    url: null,
    component: null,
    children: [
      {
        id: 2,
        code: 'system.users',
        title: '用户管理',
        path: 'system/users',
        icon: 'i-lucide-users',
        menu_item_type: 'tab',
        url: null,
        component: 'system.users',
        children: [],
        requires: 'system:user:read',
      },
      {
        id: 3,
        code: 'system.roles',
        title: '角色管理',
        path: 'system/roles',
        icon: 'i-lucide-user-cog',
        menu_item_type: 'tab',
        url: null,
        component: 'system.roles',
        children: [],
        requires: 'system:role:read',
      },
      {
        id: 5,
        code: 'system.embedded',
        title: '内嵌页面（iframe）',
        path: 'system/embedded',
        icon: 'i-lucide-frame',
        menu_item_type: 'iframe',
        url: 'https://nuxt.com',
        component: null,
        children: [],
      },
      {
        id: 4,
        code: 'system.docs',
        title: 'Nuxt 文档（外链）',
        path: null,
        icon: 'i-lucide-external-link',
        menu_item_type: 'link',
        url: 'https://nuxt.com',
        component: null,
        children: [],
      },
    ],
  },
]

export function protoPermissionsOf(identity: 'admin' | 'viewer'): string[] {
  return identity === 'admin' ? ['*'] : ['system:role:read']
}

/** 模拟 `GET /users/me` 的 menus：后端已按权限过滤，前端不参与判断。 */
export function protoMenusFor(identity: 'admin' | 'viewer', latencyMs = 300): Promise<ProtoMenu[]> {
  const perms = protoPermissionsOf(identity)
  const visible = (menu: ProtoMenu): boolean =>
    !menu.requires || perms.includes('*') || perms.includes(menu.requires)
  const walk = (items: ProtoMenu[]): ProtoMenu[] =>
    items
      .filter(visible)
      .map(item => ({ ...item, children: walk(item.children) }))
      .filter(item =>
        item.menu_item_type === 'tab'
        || item.menu_item_type === 'link'
        || item.menu_item_type === 'iframe'
        || item.children.length > 0)
  return new Promise(resolve => setTimeout(() => resolve(walk(FULL)), latencyMs))
}

/** 扁平化 path → menu，供 (a) 的 catch-all 按 slug 查。 */
export function protoFlatten(menus: ProtoMenu[], prefix = '/'): Map<string, ProtoMenu> {
  const map = new Map<string, ProtoMenu>()
  for (const menu of menus) {
    // iframe 也要能被按路径找到：它没有组件名，但有 path
    if ((menu.menu_item_type === 'tab' || menu.menu_item_type === 'iframe') && menu.path) {
      map.set(prefix + menu.path, menu)
    }
    if (menu.children.length) for (const [k, v] of protoFlatten(menu.children, prefix)) map.set(k, v)
  }
  return map
}
