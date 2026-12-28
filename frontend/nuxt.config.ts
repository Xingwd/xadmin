import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'

const require = createRequire(import.meta.url)
const lucideCollection = JSON.parse(
  readFileSync(require.resolve('@iconify-json/lucide/icons.json'), 'utf-8'),
) as { icons: Record<string, unknown> }
const lucideIcons = Object.keys(lucideCollection.icons).map(
  (name) => `lucide:${name}`,
)

export default defineNuxtConfig({
  ssr: false,

  modules: [
    '@nuxt/ui',
    '@pinia/nuxt',
    '@nuxtjs/i18n',
    '@nuxt/eslint',
    './modules/lucide-icons',
  ],

  icon: {
    // 菜单图标来自数据库，编译期无法静态扫描，因此把整包 Lucide 本地打包，
    // 并关闭远程 Iconify API 回退，离线也能渲染任意 `i-lucide-*` 图标。
    provider: 'none',
    clientBundle: {
      icons: lucideIcons,
      sizeLimitKb: 0,
    },
  },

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
