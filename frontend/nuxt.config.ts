export default defineNuxtConfig({
  ssr: false,

  modules: ['@nuxt/ui', '@pinia/nuxt', '@nuxtjs/i18n', '@nuxt/eslint'],

  css: ['~/assets/css/main.css'],

  devtools: { enabled: process.env.NUXT_DEVTOOLS === 'true' },

  colorMode: {
    classSuffix: '',
  },

  runtimeConfig: {
    public: {
      apiBase: '',
    },
  },

  nitro: {
    output: {
      publicDir: '../backend/app/frontend',
    },
    devProxy: {
      '/api': {
        target: `${process.env.NUXT_PUBLIC_API_BASE || 'http://localhost:8000'}/api`,
        changeOrigin: true,
      },
    },
  },

  i18n: {
    defaultLocale: 'zh-cn',
    locales: [
      { code: 'zh-cn', name: '简体中文', language: 'zh-CN', file: 'zh-cn.json' },
      { code: 'en', name: 'English', language: 'en', file: 'en.json' },
    ],
    strategy: 'no_prefix',
    langDir: 'locales',
    detectBrowserLanguage: false,
    compilation: { strictMessage: true },
  },

  compatibilityDate: '2026-12-24',
})
