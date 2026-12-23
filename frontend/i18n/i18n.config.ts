// 两种语言共用同一套日期 / 数字格式选项；实际展示格式由当前 locale 的 Intl 规则决定。
const DATETIME_FORMAT = {
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hour12: false,
} as const

const DATE_FORMAT = {
  month: 'short',
  day: 'numeric',
} as const

const NUMBER_FORMATS = {
  decimal: { style: 'decimal' },
  compact: { notation: 'compact', maximumFractionDigits: 1 },
  percent: { style: 'percent', maximumFractionDigits: 0, signDisplay: 'exceptZero' },
} as const

export default defineI18nConfig(() => ({
  legacy: false,
  fallbackLocale: 'zh-cn',
  missingWarn: import.meta.dev,
  fallbackWarn: import.meta.dev,
  // 日期与数字的展示格式按语言定义；页面统一通过 app/composables/useFormatters.ts 使用。
  datetimeFormats: {
    'zh-cn': { datetime: DATETIME_FORMAT, date: DATE_FORMAT },
    'en': { datetime: DATETIME_FORMAT, date: DATE_FORMAT },
  },
  numberFormats: {
    'zh-cn': NUMBER_FORMATS,
    'en': NUMBER_FORMATS,
  },
}))
