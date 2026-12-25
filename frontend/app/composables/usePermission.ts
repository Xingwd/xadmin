/**
 * Single entry point for permission-based UI gating.
 *
 * Permission codes come from `GET /users/me` (`permissions`), with `*` meaning
 * every permission (superuser). Never derive permission semantics from route
 * names or menu labels.
 */
export function usePermission() {
  const auth = useAuthStore()

  const permissions = computed(() => auth.user?.permissions ?? [])

  function hasPermission(code: string): boolean {
    const granted = permissions.value
    return granted.includes('*') || granted.includes(code)
  }

  function hasAnyPermission(codes: string[]): boolean {
    return codes.some((code) => hasPermission(code))
  }

  return {
    permissions,
    hasPermission,
    hasAnyPermission,
  }
}
