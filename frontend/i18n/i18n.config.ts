export default defineI18nConfig(() => ({
  legacy: false,
  fallbackLocale: 'zh-cn',
  missingWarn: import.meta.dev,
  fallbackWarn: import.meta.dev,
}))
