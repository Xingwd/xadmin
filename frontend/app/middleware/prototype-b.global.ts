// PROTOTYPE —— (b) 的全局引导中间件。
//   naive   ：什么都不做 → 复现「深链在路由注册前到达 → 404」
//   guarded ：先注册再放行 → 验证这是否是修复
export default defineNuxtRouteMiddleware(async (to) => {
  if (!to.path.startsWith('/b')) return

  const mode = useBMode()
  const router = useRouter()

  protoProbe('b', 'middleware-enter', {
    to: to.fullPath,
    mode: mode.value,
    matchedName: String(to.name ?? ''),
    hasUsers: router.hasRoute('system.users'),
  })

  if (mode.value === 'naive' || isProtoBBooted()) return

  await bootProtoB(`middleware:${to.fullPath}`)

  const resolved = router.resolve(to.fullPath)
  protoProbe('b', 'middleware-after-boot', {
    to: to.fullPath,
    matchedName: String(to.name ?? ''),
    resolvedName: String(resolved.name ?? ''),
    hasUsers: router.hasRoute('system.users'),
  })

  // 注册后重新解析；真正无权限/不存在的路径才去 404
  if (!resolved.name || String(resolved.name).startsWith('404')) {
    protoProbe('b', 'middleware-unresolvable', { to: to.fullPath })
    return navigateTo(`/404?from=${encodeURIComponent(to.fullPath)}`, { redirectCode: 302 })
  }
  if (to.name !== resolved.name) {
    protoProbe('b', 'middleware-rescue', { to: to.fullPath, resolvedName: String(resolved.name) })
    return navigateTo(to.fullPath, { redirectCode: 302, replace: true })
  }
})
