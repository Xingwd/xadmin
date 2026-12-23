/**
 * 本地化日期 / 数字展示的唯一入口（#62）。
 * 格式定义在 `i18n/i18n.config.ts` 的 datetimeFormats / numberFormats，随当前语言响应式变化。
 */
export function useFormatters() {
  const { d, n } = useI18n()

  function formatDateTime(value: string | null | undefined): string {
    if (!value) return '—'
    const date = new Date(value)
    if (Number.isNaN(date.getTime())) return '—'
    return d(date, 'datetime')
  }

  /** 解析 YYYY-MM-DD 日历日并按当前语言格式化（用于图表横轴等纯日期展示）。 */
  function formatDate(value: string | null | undefined): string {
    if (!value) return '—'
    const date = new Date(`${value}T00:00:00`)
    if (Number.isNaN(date.getTime())) return '—'
    return d(date, 'date')
  }

  function formatNumber(value: number): string {
    return n(value, 'decimal')
  }

  function formatCompactNumber(value: number): string {
    return n(value, 'compact')
  }

  /** 入参是比例（如 0.5 表示 50%），先四舍五入到整数百分点再交给 locale 格式化。 */
  function formatPercent(value: number): string {
    const rounded = Math.round(value * 100) / 100
    return n(rounded === 0 ? 0 : rounded, 'percent')
  }

  return { formatDateTime, formatDate, formatNumber, formatCompactNumber, formatPercent }
}
