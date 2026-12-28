/** Format an ISO timestamp in the active locale as `YYYY/MM/DD HH:mm:ss`. */
export function formatDateTime(
  value: string | null | undefined,
  locale: string,
  empty = '—',
): string {
  if (!value) return empty
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat(locale, {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(date)
}
