/**
 * Permission codes shared across frontend gating.
 *
 * Must stay aligned with the backend registry in `backend/app/core/permissions.py`.
 * Gating always compares these exact codes (never route names or menu labels).
 */
export const PERMISSIONS = {
  SYSTEM_USER_READ: 'system:user:read',
  SYSTEM_USER_CREATE: 'system:user:create',
  SYSTEM_USER_UPDATE: 'system:user:update',
  SYSTEM_USER_DELETE: 'system:user:delete',

  SYSTEM_ROLE_READ: 'system:role:read',
  SYSTEM_ROLE_CREATE: 'system:role:create',
  SYSTEM_ROLE_UPDATE: 'system:role:update',
  SYSTEM_ROLE_DELETE: 'system:role:delete',

  SYSTEM_MENU_READ: 'system:menu:read',
  SYSTEM_MENU_CREATE: 'system:menu:create',
  SYSTEM_MENU_UPDATE: 'system:menu:update',
  SYSTEM_MENU_DELETE: 'system:menu:delete',

  SYSTEM_PERMISSION_READ: 'system:permission:read',
  SYSTEM_PERMISSION_CREATE: 'system:permission:create',
  SYSTEM_PERMISSION_UPDATE: 'system:permission:update',
  SYSTEM_PERMISSION_DELETE: 'system:permission:delete',

  SYSTEM_OPERATION_LOG_READ: 'system:operation-log:read',
  SYSTEM_OPERATION_LOG_DELETE: 'system:operation-log:delete',
} as const

/** Exact-code check shared by `usePermission()` and the route middleware. */
export function hasPermissionCode(
  granted: readonly string[] | null | undefined,
  code: string,
): boolean {
  if (!granted) return false
  return granted.includes('*') || granted.includes(code)
}
