// PROTOTYPE —— 会话 stub。用 cookie，因为「硬刷新深链」要求登录态活过刷新。
export type ProtoIdentity = 'admin' | 'viewer'

export const IDENTITIES: Record<ProtoIdentity, { label: string, permissions: string[] }> = {
  admin: { label: 'superuser', permissions: ['*'] },
  viewer: { label: '受限用户（只有 role:read）', permissions: ['system:role:read'] },
}

export function useProtoIdentity() {
  return useCookie<ProtoIdentity>('prototype_identity', { default: () => 'admin' })
}

export type BMode = 'naive' | 'guarded'

export function useBMode() {
  return useCookie<BMode>('prototype_b_mode', { default: () => 'guarded' })
}
