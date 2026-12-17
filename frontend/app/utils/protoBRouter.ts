// PROTOTYPE —— (b) 的运行时路由注册，对应旧实现 handleRoute()/addRouteAll()。
import type { Router } from 'vue-router'
import type { ProtoMenu } from './protoMenus'

export interface ProtoRegistration {
  remove: () => void
  name: string
  path: string
}

const registered: ProtoRegistration[] = []

export function protoRegisteredRoutes() {
  return [...registered]
}

export function protoClearRoutes() {
  while (registered.length) registered.pop()!.remove()
}

export function protoBuildRoutes(menus: ProtoMenu[]) {
  const out: Array<{ path: string, name: string, loader?: () => Promise<unknown>, props?: Record<string, unknown> }> = []
  const walk = (items: ProtoMenu[]) => {
    for (const menu of items) {
      if (menu.menu_item_type === 'iframe' && menu.path) {
        if (!menu.url) {
          protoProbe('b', 'skip-iframe-without-url', { code: menu.code })
        }
        else {
          // iframe 菜单在 (b) 里就是一条挂 IframeView 的路由，payload 在 meta 里
          out.push({
            path: menu.path.replace(/^\//, ''),
            name: menu.code,
            loader: () => import('~/prototype/views/IframeView.vue'),
            props: { url: menu.url },
          } as never)
        }
      }
      if (menu.menu_item_type === 'tab' && menu.path) {
        if (!menu.component) {
          protoProbe('b', 'skip-tab-without-component', { code: menu.code, path: menu.path })
        }
        else {
          out.push({
            // 关键：子路由必须是**相对路径**。绝对路径会让 addRoute(parent) 忽略父级前缀，
            // 注册出来的路由就成了 /system/users 而不是 /b/system/users。
            path: menu.path.replace(/^\//, ''),
            name: menu.code,
            loader: PROTO_REGISTRY[menu.component],
          })
        }
      }
      if (menu.children.length) walk(menu.children)
    }
  }
  walk(menus)
  return out
}

export function protoRegisterRoutes(router: Router, menus: ProtoMenu[], parentName: string) {
  protoClearRoutes()
  const routes = protoBuildRoutes(menus)
  const before = new Set(router.getRoutes().map(r => String(r.name)))
  for (const r of routes) {
    if (!r.loader) {
      protoProbe('b', 'skip-missing-component', { code: r.name, path: r.path })
      continue
    }
    const remove = router.addRoute(parentName, {
      path: r.path,
      name: r.name,
      component: () => r.loader!(),
      props: (r as { props?: Record<string, unknown> }).props ?? false,
      meta: { menuCode: r.name },
    } as never)
    registered.push({ remove, name: r.name, path: r.path })
  }
  const after = new Set(router.getRoutes().map(r => String(r.name)))
  protoProbe('b', 'routes-registered', {
    requested: routes.map(r => r.name),
    added: [...after].filter(n => !before.has(n)),
    total: after.size,
  })
}
