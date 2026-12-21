import { UsersService } from '~/client'
import type { UserMePublic, UserMenuTreePublic } from '~/client'

export const useUserStore = defineStore('user', () => {
  const user = ref<UserMePublic | null>(null)
  const permissions = ref<string[]>([])
  const menus = ref<UserMenuTreePublic[]>([])
  const loaded = ref(false)

  let pending: Promise<void> | null = null

  function applyMe(me: UserMePublic): void {
    user.value = me
    permissions.value = me.permissions ?? []
    menus.value = me.menus ?? []
    loaded.value = true
  }

  /** 登录后唯一的 bootstrap 入口：同一会话内只请求一次 `/users/me`。 */
  async function fetchMe(): Promise<void> {
    if (loaded.value) return
    if (!pending) {
      pending = UsersService.readUserMe()
        .then(applyMe)
        .finally(() => {
          pending = null
        })
    }
    return pending
  }

  /** 重新拉取 `/users/me`：菜单结构改动后让侧边栏与权限集立即同步。 */
  async function refreshMe(): Promise<void> {
    applyMe(await UsersService.readUserMe())
  }

  function reset(): void {
    user.value = null
    permissions.value = []
    menus.value = []
    loaded.value = false
    pending = null
  }

  return { user, permissions, menus, loaded, fetchMe, refreshMe, reset }
})
