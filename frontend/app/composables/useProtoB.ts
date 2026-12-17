// PROTOTYPE —— (b) 的引导：菜单树 → addRoute。两种时机由 middleware 决定。
// 注意：状态必须在函数内取，模块顶层调用 useState 会在导入时脱离 Nuxt 实例（E1001）。
function bootedState() {
  return useState<boolean>('proto-b-booted', () => false)
}

function pendingState() {
  return useState<Promise<void> | null>('proto-b-pending', () => null)
}

export function isProtoBBooted() {
  return bootedState().value
}

export async function bootProtoB(reason: string) {
  const pending = pendingState()
  if (pending.value) return pending.value
  pending.value = (async () => {
    const router = useRouter()
    const t0 = performance.now()
    const menus = await protoMenusFor(useProtoIdentity().value, 250)
    const before = router.hasRoute('system.users')
    protoRegisterRoutes(router, menus, 'b-shell')
    bootedState().value = true
    protoProbe('b', 'boot-complete', {
      reason,
      ms: Math.round(performance.now() - t0),
      hasUsersBefore: before,
      hasUsersAfter: router.hasRoute('system.users'),
    })
  })()
  return pending.value
}

export function resetProtoB() {
  protoClearRoutes()
  bootedState().value = false
  pendingState().value = null
}
