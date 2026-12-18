import type { Component } from 'vue'

// 逻辑组件名（= 菜单 code）→ 页面组件的静态注册表（#40）。
// 值必须是字面量路径的 () => import()，打包器才能切出独立 chunk；缺键时 catch-all 渲染页面级 404。
export const MENU_COMPONENTS: Record<string, () => Promise<{ default: Component }>> = {
  'home': () => import('~/views/home/index.vue'),
  'routine.user-info': () => import('~/views/routine/user-info/index.vue'),
  'system.menus': () => import('~/views/system/menus/index.vue'),
  'system.permissions': () => import('~/views/system/permissions/index.vue'),
  'system.roles': () => import('~/views/system/roles/index.vue'),
  'system.users': () => import('~/views/system/users/index.vue'),
  'system.operation-logs': () => import('~/views/system/operation-logs/index.vue'),
}
