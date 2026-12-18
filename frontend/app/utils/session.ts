/** 只接受站内路径作为登录后的回跳目标，避免开放重定向。 */
export function safeRedirect(target: unknown): string | null {
  if (typeof target !== 'string') return null
  if (!target.startsWith('/') || target.startsWith('//')) return null
  if (target === '/login' || target.startsWith('/login?') || target.startsWith('/login/')) {
    return null
  }
  return target
}

/** 回登录页时保留来源路径（根路径不带 redirect）。 */
export function loginRedirectQuery(fullPath: string): Record<string, string> {
  return fullPath && fullPath !== '/' ? { redirect: fullPath } : {}
}

/** 从拦截器抛出的错误（通常是解析后的响应体）里取出可读消息。 */
export function getApiErrorMessage(error: unknown): string {
  if (typeof error === 'string') return error
  if (error && typeof error === 'object' && 'detail' in error) {
    const detail = (error as { detail: unknown }).detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      return detail
        .map((item) => {
          if (item && typeof item === 'object' && 'msg' in item) {
            const msg = (item as { msg: unknown }).msg
            return typeof msg === 'string' ? msg : ''
          }
          return ''
        })
        .filter(Boolean)
        .join('; ')
    }
  }
  if (error instanceof Error) return error.message
  return ''
}
