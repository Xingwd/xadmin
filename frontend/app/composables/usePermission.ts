import { useUserStore } from '~/stores/user'

/**
 * 按钮/行内操作的唯一权限门控入口（ADR-0002 / #33）。
 * 读取 `/users/me` 下发的权限集；未授权由调用方隐藏入口，菜单恒由后端过滤。
 */
export function usePermission() {
  const userStore = useUserStore()

  function can(code: string): boolean {
    return userStore.permissions.includes(code) || userStore.permissions.includes('*')
  }

  return { can }
}
