export default defineNuxtConfig({
  // 纯后台 SPA：不走服务端渲染，构建产物是静态文件，由后端同源托管。

  modules: [
    '@nuxt/ui',
    '@nuxtjs/i18n',
    '@pinia/nuxt',
    '@pinia/colada-nuxt',
    '@nuxt/eslint',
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

  runtimeConfig: {
    public: {
      // 开发期指向本地后端；生产同源托管时可留空。
      apiBase: 'http://localhost:8000',
    },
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
    // 语言包里有 <domain> 这类尖括号时，严格校验会让构建失败。
    compilation: { strictMessage: false },
    detectBrowserLanguage: {
      useCookie: true,
      cookieKey: 'xadmin_i18n_locale',
      redirectOn: 'root',
    },
  },
})
