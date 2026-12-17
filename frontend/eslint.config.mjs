// @ts-check
import withNuxt from './.nuxt/eslint.config.mjs'

export default withNuxt({
  // 原型脚本是一次性调试代码，不按应用代码规范检查（原型分支不合并）。
  ignores: ['prototype/**'],
})
