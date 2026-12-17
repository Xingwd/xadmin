// PROTOTYPE —— 逻辑组件名 → 组件的注册表。两条路共用，这正是 `component` 契约要指向的东西。
// loader 必须是**静态可分析的动态 import**（字面量路径），打包器才切得出独立 chunk。
export const PROTO_REGISTRY: Record<string, () => Promise<{ default: Component }>> = {
  'system.users': () => import('~/prototype/views/UserView.vue'),
  'system.roles': () => import('~/prototype/views/RoleView.vue'),
}
