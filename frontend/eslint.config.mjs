import withNuxt from './.nuxt/eslint.config.mjs'

export default withNuxt({
  ignores: ['app/client/**', 'playwright-report/**', 'blob-report/**', 'test-results/**'],
}, {
  files: ['app/views/**/*.vue'],
  rules: {
    // 视图组件由静态组件注册表按逻辑组件名引用，文件名与菜单 code 对应
    'vue/multi-word-component-names': 'off',
  },
})
