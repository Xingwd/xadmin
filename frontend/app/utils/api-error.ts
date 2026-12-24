export function getApiErrorDetail(error: unknown): string | undefined {
  if (!error || typeof error !== 'object') {
    return typeof error === 'string' && error ? error : undefined
  }

  const detail = (error as { detail?: unknown }).detail
  if (typeof detail === 'string') {
    return detail
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { msg?: unknown }
    return typeof first?.msg === 'string' ? first.msg : undefined
  }
  return undefined
}
