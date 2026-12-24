import withNuxt from './.nuxt/eslint.config.mjs'

export default withNuxt({
  ignores: ['app/client/**', 'playwright-report/**', 'blob-report/**', 'test-results/**'],
})
