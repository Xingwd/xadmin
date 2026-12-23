import lucideIcons from '@iconify-json/lucide/icons.json'

export default defineNuxtConfig({
  // 纯后台 SPA：不走服务端渲染，构建产物是静态文件，由后端同源托管。

  modules: [
    '@nuxt/ui',
    '@nuxtjs/i18n',
    '@pinia/nuxt',
    '@pinia/colada-nuxt',
    '@nuxt/eslint',
    './modules/lucide-icon-names',
  ],
  ssr: false,

  devtools: { enabled: true },

  app: {
    head: {
      title: 'XAdmin',
      meta: [{ name: 'viewport', content: 'width=device-width, initial-scale=1' }],
    },
  },

  css: ['~/assets/css/main.css'],

  // 暗色模式三态：未选择时跟随系统，无系统偏好时回退亮色；偏好存 localStorage（nuxt-color-mode）。
  colorMode: {
    preference: 'system',
    fallback: 'light',
  },

  runtimeConfig: {
    public: {
      // 开发期指向本地后端；生产同源托管时为空。可用 NUXT_PUBLIC_API_BASE 覆盖。
      apiBase: process.env.NUXT_PUBLIC_API_BASE
        ?? (process.env.NODE_ENV === 'development' ? 'http://localhost:8000' : ''),
    },
  },

  // 静态托管下不让 /login 生成目录页，避免 /login -> /login/ 的 307；由后端 index.html 回退直接服务。
  routeRules: {
    '/login': { prerender: false },
  },
  compatibilityDate: '2026-12-16',

  typescript: {
    strict: true,
  },

  eslint: {
    config: {
      stylistic: true,
    },
  },

  i18n: {
    // 后台 SPA：URL 不带语言前缀，避免与菜单/路由耦合。
    strategy: 'no_prefix',
    defaultLocale: 'zh-cn',
    langDir: 'locales',
    locales: [
      { code: 'zh-cn', language: 'zh-CN', name: '中文简体', file: 'zh-cn.ts' },
      { code: 'en', language: 'en', name: 'English', file: 'en.ts' },
    ],
    // 文案里的尖括号占位符必须使用 literal interpolation 转义；check:i18n 会拦截未转义的尖括号。
    compilation: { strictMessage: true },
    detectBrowserLanguage: {
      useCookie: true,
      cookieKey: 'xadmin_i18n_locale',
      redirectOn: 'root',
    },
  },

  // 菜单图标统一 lucide（i-lucide-*），整包本地打包，运行期不访问 Iconify API（离线/corpro 内网可用）。
  icon: {
    provider: 'none',
    customCollections: [
      {
        prefix: 'lucide',
        icons: lucideIcons.icons,
        aliases: lucideIcons.aliases,
      },
    ],
    clientBundle: {
      scan: true,
      // 整包 lucide 约 790KB（未压缩），高于默认 256KB 上限。
      sizeLimitKb: 1024,
    },
  },
})
