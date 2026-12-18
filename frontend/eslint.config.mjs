// @ts-check
import withNuxt from './.nuxt/eslint.config.mjs'

export default withNuxt({
  // 生成物由 openapi-ts 产出，不参与手写代码风格检查。
  ignores: ['app/client/**'],
})
