// @ts-check
import withNuxt from './.nuxt/eslint.config.mjs'

// 日期 / 数字展示统一走 useFormatters()（i18n/i18n.config.ts 的 formats），
// 禁止在 app 代码里直接调用 Intl 或 toLocale*，避免绕过语言切换（#62 retro）。
const LOCALE_FORMAT_MESSAGE = 'Use useFormatters() from ~/composables/useFormatters instead of locale formatting directly (see #62).'

export default withNuxt(
  {
    // 生成物由 openapi-ts 产出，不参与手写代码风格检查。
    ignores: ['app/client/**'],
  },
  {
    files: ['app/**/*.{vue,ts}'],
    ignores: ['app/client/**'],
    rules: {
      'no-restricted-syntax': [
        'error',
        {
          selector: 'CallExpression[callee.property.name=/^toLocale(String|DateString|TimeString)$/]',
          message: LOCALE_FORMAT_MESSAGE,
        },
        {
          selector: 'NewExpression[callee.object.name="Intl"]',
          message: LOCALE_FORMAT_MESSAGE,
        },
        {
          selector: 'CallExpression[callee.object.name="Intl"]',
          message: LOCALE_FORMAT_MESSAGE,
        },
      ],
    },
  },
)
