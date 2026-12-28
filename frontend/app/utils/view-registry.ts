import { defineAsyncComponent, type Component } from 'vue'

/**
 * Static registry mapping a menu's logical component name to its page component.
 *
 * Keys are literal and import paths are literal so the bundler can split each
 * view. A missing key resolves to `null`, and the menu route page renders 404.
 */
const loaders: Record<string, () => Promise<Component>> = {
  dashboard: () => import('~/views/dashboard.vue'),
  items: () => import('~/views/items.vue'),
  'system.users': () => import('~/views/system/users.vue'),
  'system.roles': () => import('~/views/system/roles.vue'),
  'system.permissions': () => import('~/views/system/permissions.vue'),
  'system.menus': () => import('~/views/system/menus.vue'),
  'system.operation-logs': () => import('~/views/system/operation-logs.vue'),
  'routine.user-info': () => import('~/views/routine/userInfo.vue'),
}

const cache = new Map<string, Component>()

export function hasViewComponent(name: string): boolean {
  return name in loaders
}

export function resolveViewComponent(name: string): Component | null {
  const loader = loaders[name]
  if (!loader) return null
  let component = cache.get(name)
  if (!component) {
    component = defineAsyncComponent(loader)
    cache.set(name, component)
  }
  return component
}
