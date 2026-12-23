# @nuxtjs/i18n 在 `ssr: false` 下的行为与「每语言整包」配置

> 对应 issue：[#32 研究：@nuxtjs/i18n 在 ssr:false 下的行为与整包配置](https://github.com/Xingwd/xadmin/issues/32)
>
> 研究日期：2026-12-16。文中所有版本号与行为均以当时的官方发布为准。

## TL;DR

1. `@nuxtjs/i18n` 在 `ssr: false` 下**正常工作**，且这是模块显式支持的路径：SPA 下模块**强制**从客户端 chunk 加载语言包，而不是走 `/_i18n/.../messages.json` 接口。
2. v10 已经**彻底移除 `lazy` 选项**——「懒加载」不再是开关，而是 locale 文件的默认行为。「每语言整包」的正确做法是：**每个 locale 配一个文件，全部 key 放进去**；不需要、也无法通过关掉 lazy 来把语言包并进主 bundle。
3. 语言切换**不再需要整页 reload**。`setLocale()` 是纯响应式的，URL 不变（`no_prefix`），不产生新的 document 请求。**注意**：模块对 `locales[].file` / `files` 仍是**按需 dynamic import**，只有当前 locale 的 chunk 在启动时加载——这正是我们要的，也不影响响应式切换。
4. Nuxt UI 4.12+ 在检测到 `@nuxtjs/i18n` 时会**自动注入**插件，跟随 `$i18n.locale` 切换自身 50+ 语言文案（日期、分页 `aria-label` 等）。**不需要手写 `UApp :locale` 绑定**。
5. 对当前 ~300 key / 14 namespace / 每语言约 5–6 KB gzip 的体量，**一个文件 per locale 完全合理**。若想保留目录结构，用 `files: [...]` 拆成多文件、启动时整组加载，同样不会退化成按路由懒加载。

## 1. 版本与兼容性

### 1.1 当前版本

| 包 | 版本 | 来源 |
| --- | --- | --- |
| `@nuxtjs/i18n` | **10.8.0**（`latest`） | `npm view @nuxtjs/i18n dist-tags`；[v10.8.0 release](https://github.com/nuxt-modules/i18n/releases/tag/v10.8.0)，2026-12-02 |
| `nuxt` | 4.7.1 | `npm view nuxt version` |
| `vue-i18n` | 11.4.25（随 i18n 模块依赖） | `npm view @nuxtjs/i18n@10.8.0 dependencies` |
| `@nuxt/ui` | 4.13.2 | `npm view @nuxt/ui version` |

- 模块 `package.json` **没有声明 `peerDependencies`**，只在 `engines` 里要求 `node >= 20.11.1`；Nuxt 版本约束写在模块元数据 `compatibility.nuxt: ">=3.0.0-rc.11"` 中（见 `@nuxtjs/i18n@10.8.0` 的 `dist/module.mjs`）。
- 所以 **Nuxt 4.7.1 在支持范围内**，无需退回 Nuxt 3。
- 模块依赖 `@nuxt/kit ^4.7.0`、`vue-router ^5.5.1`；Nuxt 4.7.1 自带 `vue-router ^5.5.3`，两者一致。
- v10.7.0 起支持 Nuxt 5 server runtime（[v10.7.0 release](https://github.com/nuxt-modules/i18n/releases/tag/v10.7.0)），说明 v10 是横跨 Nuxt 4/5 的版本线。

> **Node 版本提醒**：Nuxt 4 要求 Node `^22.21.0 || ^24.11.0 || >=26.0.0`，本机默认的 20.20.2 会触发 Nuxt 的 unsupported 警告。这与 i18n 无关，但新基座应把 Node 钉到 22 LTS 以上。

### 1.2 v10 的关键破坏性变更（与本次决策直接相关）

官方迁移指南明确写着（来源：[Migration Guide](https://i18n.nuxtjs.org/docs/guide/migrating)）：

| 状态 | 选项 | 说明 |
| --- | --- | --- |
| **removed** | `lazy` | *"Lazy loading of locale messages is now enabled for all locale files."* |

同一页还列出 `runtimeConfig` 中移除的 `lazy`、`strategy`、`trailingSlash` 等。也就是说：

- 网上大量 v7/v8 时代的「`lazy: false` 就能整包」教程**在 v10 已失效**；
- 现在**没有**「把所有 locale 打进主 bundle」的开关，模块的设计就是「每个 locale 一个（或一组）可 dynamic import 的 chunk」。

### 1.3 `ssr: false` 的已知问题

模块源码对 SPA 有显式分支，而不是「顺手支持」：

```ts
// src/runtime/shared/delivery.ts
export function createRuntimeLoaderPredicate(config: DeliveryConfig) {
  return (locale: Locale) =>
    !config.ssr                                    // ← SPA：一律走 loader
    || config.undeliverable.includes(locale)
    || (config.dynamic.includes(locale) && (config.prerender || config.ssg))
}
```

来源：[`src/runtime/shared/delivery.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/runtime/shared/delivery.ts)。

配套的构建期模板做同样判断，在 `!ctx.ssr` 时保留真实 loader：

```ts
// src/template.ts
const appLoad = (load: string, locale: string) => {
  if (server || nuxt.options.dev || !ctx.ssr) { return load }   // ← SPA 保留 loader
  ...
  if (!ctx.dynamicLocales.includes(locale)) { return STUB_LOADER }
  ...
}
```

来源：[`src/template.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/template.ts)。

**结论：SPA 下语言包从客户端 chunk 加载，不请求 `/_i18n/:hash/:locale/messages.json`。** 我在本地用 Nuxt 4.7.1 + i18n 10.8.0 + `ssr: false` 实测确认：构建产物里 `_i18n` 路由虽存在于 nitro bundle，浏览器运行期 **零次** `messages.json` 请求（见附录）。

历史坑（均已修复，仅作背景）：

- [#3645](https://github.com/nuxt-modules/i18n/issues/3645) / [PR #3646](https://github.com/nuxt-modules/i18n/pull/3646)（2025-05-26 合入）：「static site + `ssr: false` 时 404 请求 `/_i18n/en/messages.json`」。修复方式正是「`ssr` 关闭时不要走 server route」。
- [#4189](https://github.com/nuxt-modules/i18n/issues/4189) / [PR #4191](https://github.com/nuxt-modules/i18n/pull/4191)（2026-11-19 合入，v10.7.0）：「`ssr: false` + `componentIslands` 时客户端 ship 空 loader」。
- [#3989](https://github.com/nuxt-modules/i18n/issues/3989)：`no_prefix` + SPA 下 `<NuxtLink>` 失效（10.3.0 回归）。该 issue 以 `needs reproduction` 关闭，未被确认为 bug。若走 `no_prefix`，用 `setLocale()` 而不是链接切语言，可完全绕开。

> **仍未关闭**：[#2820](https://github.com/nuxt-modules/i18n/issues/2820)（2024-02 至今 open）`ssr: false` + `strategy: 'prefix'` + `skipSettingLocaleOnNavigate: true` 时首页不重定向。只有同时用 `prefix` 策略和「等待页面过渡」才踩到，本项目不需要。

## 2. 「每语言整包」的配置形状

### 2.1 相关选项（均来自官方 Options 页）

| 选项 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `langDir` | `string \| null` | `'locales'` | 语言包目录，**相对 `restructureDir`（默认 `i18n/`）解析**。绝对路径在生产环境会失败。 |
| `locales[].file` | `string \| { path, cache? }` | — | 该 locale 的语言包文件，相对 `langDir` 解析。 |
| `locales[].files` | `(string \| { path, cache? })[]` | — | 同一 locale 的多文件，**按数组顺序加载，后者覆盖前者**。 |
| `vueI18n` | `string` | `''` | Vue I18n 运行时配置文件路径，相对 `i18n/` 解析；默认自动找 `i18n.config{.js,.mjs,.ts}`。 |
| `compilation.strictMessage` | `boolean` | `true` | 语言包含 HTML 标签时**构建报错**（详见 §4.1）。 |
| `strategy` | 4 选 1 | `'prefix_except_default'` | SPA 后台推荐 `'no_prefix'`。 |

来源：[Options](https://i18n.nuxtjs.org/docs/api/options) 的 `langDir` / `locales` / `file` / `files` / `vueI18n` / `compilation` / `strategy` 各节。

### 2.2 多文件能否合并？

**能，且是官方推荐用法**（来源：[Lazy-load translations](https://i18n.nuxtjs.org/docs/guide/lazy-load-translations)）：

> `@nuxtjs/i18n` will load locale messages with lazy loading in the order of the array specified in `files`. It then overrides the locale messages in the order in which they were loaded.

合并由运行时 `deepCopy` 完成（**深层递归合并 + 同 key 后者覆盖**，不删除前者独有的 key）：

```ts
// src/runtime/shared/messages.ts
export async function getLocaleMessagesMerged(locale, loaders = []) {
  const messages = await Promise.all(loaders.map(loader => ...getLocaleMessages(locale, loader)))
  const merged = {}
  for (const message of messages) { deepCopy(message, merged) }
  return merged
}
```

来源：[`src/runtime/shared/messages.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/runtime/shared/messages.ts)。我用 `@intlify/shared` 的 `deepCopy` 验证：`{system:{users:{a:1}}}` + `{system:{roles:{b:2}}}` → `{system:{users:{a:1},roles:{b:2}}}`，同路径直接覆盖。**因此按 namespace 拆文件时，各文件可安心写 `system: {...}` 这样的路径前缀，只要同一 locale 内不重复定义同一个叶子 key。**

### 2.3 推荐配置（本项目目标形态）

```ts
// nuxt.config.ts
export default defineNuxtConfig({
  ssr: false,
  modules: ['@nuxt/ui', '@nuxtjs/i18n'],
  i18n: {
    // 后台 SPA：URL 不带语言前缀，避免与菜单/路由耦合
    strategy: 'no_prefix',
    defaultLocale: 'zh-cn',

    // 语言包目录：i18n/locales（langDir 相对 restructureDir = i18n/ 解析）
    langDir: 'locales',

    // 每语言一个文件 =「整包」，启动时即加载
    locales: [
      { code: 'zh-cn', language: 'zh-CN', name: '中文简体', file: 'zh-cn.ts' },
      { code: 'en',    language: 'en',    name: 'English',  file: 'en.ts' },
    ],

    // 语言包里有 <domain> 这类尖括号时，必须关掉严格 HTML 校验（见 §4.1）
    compilation: { strictMessage: false },

    // 语言切换器依赖浏览器语言探测 + cookie 记忆
    detectBrowserLanguage: {
      useCookie: true,
      cookieKey: 'xadmin_i18n_locale',
      redirectOn: 'root',
    },
  },
})
```

对应目录：

```
i18n/
├── locales/
│   ├── zh-cn.ts     # export default { ... 全部 namespace ... }
│   └── en.ts
└── i18n.config.ts   # 可选：放 fallbackLocale 等运行时选项
```

`i18n/i18n.config.ts` 只放 Vue I18n 的**运行时**选项（`fallbackLocale`、`missingWarn` 等）。官方建议：能用 `nuxt.config` 的 `i18n` 键表达的（`locales`、`defaultLocale`）就放那边，因为模块在构建期据此优化（[Vue I18n Configuration](https://i18n.nuxtjs.org/docs/getting-started/vue-i18n)）：

```ts
// i18n/i18n.config.ts
export default defineI18nConfig(() => ({
  legacy: false,                 // Composition API（模块默认即 composition）
  fallbackLocale: 'zh-cn',
  missingWarn: import.meta.dev,
  fallbackWarn: import.meta.dev,
}))
```

> **注意**：`locales` 和 `defaultLocale` **只能**写在 `nuxt.config`。官方原文：*"Locales that only exist as keys of messages in i18n.config.ts are unknown to the module"* —— 只出现在 `i18n.config.ts` 的 `messages` 里的 locale，对路由、cookie、浏览器探测都不可见。

### 2.4 「整包」到底整到什么程度？

这是最容易被误解的一点。**`file` / `files` 仍然是被 `dynamic import()` 的 chunk**，即使 SPA 也是如此：

- 启动时只请求**当前 locale** 的文件；
- 切到另一语言时，**首次**切换才拉那个 locale 的 chunk，之后命中缓存；
- 多文件配置会拆成**多个 chunk**，同一 locale 的多个文件在切换时**并行**加载（[PR #3875](https://github.com/nuxt-modules/i18n/pull/3875)，2025-11-14 合入，修复了此前的串行加载）。

我在本地实测（Nuxt 4.7.1 + i18n 10.8.0，`ssr: false`）：

| 配置 | 启动时请求的 locale chunk | 切到 en 时新增 |
| --- | --- | --- |
| 每语言单文件 | 1 个（当前 locale） | 1 个 |
| 每语言 3 个 namespace 文件 | 3 个（当前 locale 全部） | 3 个 |

**关键结论：不存在「切语言后按某页面加载某 namespace」的行为——`files` 里的文件是整组加载的。** 这正好符合「弃用按路由懒加载」的决策：切到某语言 = 该语言全部 namespace 一次到位，之后任何路由都不会再产生翻译加载。

若确实想让「一次 document 加载就带着两种语言」，唯一办法是把两个 locale 的 messages 全部塞进 `i18n.config.ts`。实测这样 messages 会被打进一个**在启动时无条件加载**的 chunk（与 locale 不同，它不受「当前 locale」约束），等于首屏带上两种语言。**不推荐**：当前整包体量只有 ~5-6 KB gzip，按需拉一次的成本远低于此（见 §6）。

## 3. 语言切换是否还需要整页 reload？

**不需要。** 现状里的 `location.reload()` 是手写方案的产物，不是 `@nuxtjs/i18n` 的要求。

### 3.1 源码依据

```ts
// src/runtime/plugins/i18n.ts
composer.setLocale = async (locale: string) => {
  await loadAndSetLocale(nuxt, locale)                                                      // 1. 加载消息并设 locale
  await nuxt.runWithContext(() => navigate(nuxt, nuxt.$router.currentRoute.value, locale))   // 2. 视策略决定是否改 URL
}
```

来源：[`src/runtime/plugins/i18n.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/runtime/plugins/i18n.ts)。

`loadAndSetLocale` 内部是 `ctx.loadMessages(locale)` + `ctx.setLocaleSuspend(locale)`（[`src/runtime/utils.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/runtime/utils.ts)），全程走 Vue 响应式 `i18n.locale.value = locale`，没有任何 `location.reload()`。

`navigate()` 只在**路由策略需要改 URL** 时动作；`no_prefix` 下 `__I18N_ROUTING__` 为 `false`，`navigate` 直接 return：

```ts
export function navigate(nuxtApp, to, locale) {
  if (!__I18N_ROUTING__) { return }   // ← no_prefix 直接退出，URL 不变
  ...
}
```

来源：[`src/runtime/utils.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/runtime/utils.ts)。生成该常量的条件见 `src/module.ts`：`__I18N_ROUTING__: JSON.stringify(nuxt.options.pages.toString() && options.strategy !== 'no_prefix')`。

### 3.2 本地实测

Nuxt 4.7.1 + `ssr: false` + `no_prefix`，`setLocale('en')` 之后：

```json
{
  "before": "你好 | 用户管理 | 首页",
  "locBefore": "zh-cn",
  "after": "Hello | Users | Home",
  "locAfter": "en",
  "i18nRequests": [],                                // 没有 messages.json 请求
  "documentRequests": ["http://127.0.0.1:3995/"]      // 仅首次加载，切换时无新 document
}
```

并用 `window.__marker = 'alive'` 验证 JS 上下文未重建（`markerSurvived: "alive"`）——**确认是纯 SPA 内切换，没有整页 reload**。

另外，`cookie` 会被自动写入：`i18n_redirected=en`（`detectBrowserLanguage.useCookie` 默认 `true`），刷新后语言保持。

### 3.3 与现状的对应关系

旧实现（`frontend/src/lang/index.ts` 的 `editDefaultLang`）：

```ts
export function editDefaultLang(lang: string): void {
    const config = useConfig()
    config.setLang(lang)
    /*
     * 语言包是按需加载的,比如默认语言为中文,则只在app实例内加载了中文语言包,所以切换语言需要进行 reload
     */
    location.reload()
}
```

注释已点明根因：**只为默认语言建立了 i18n 实例**。新方案下 `defaultLocale` 只是「首屏用哪个」，其余 locale 由 `setLocale()` 按需 merge 进来，因此可以直接删掉 `location.reload()`：

```ts
const { setLocale } = useI18n()
async function changeLocale(code: string) {
  await setLocale(code)        // 内部 loadMessages + 切换响应式 locale + 写 cookie
}
```

> **仍需注意**：`prefix*` 策略下 `setLocale()` 会触发 router 导航（正常 SPA 跳转，不是 reload）；`no_prefix` 下 URL 完全不变。
>
> **例外**：`skipSettingLocaleOnNavigate: true` 时 locale 会「挂起」，需 `finalizePendingLocaleChange()` 才生效（[Lang Switcher](https://i18n.nuxtjs.org/docs/guide/lang-switcher)）。本项目不需要该选项。

## 4. 两个必须知道的坑

### 4.1 `compilation.strictMessage` 会把现有文案判为 HTML

现有语言包里有一条：

```ts
// frontend/src/lang/zh-cn/system/permissions.ts
'Code help': '格式为 <domain>:<resource>:<action>。',
// en: 'Format: <domain>:<resource>:<action>.'
```

`@intlify/message-compiler` 的 `detectHtmlTag` 对这两个字符串都返回 `true`（我直接调用该函数验证过）。`compilation.strictMessage` 默认为 `true`，于是**构建直接失败**：

```
[unplugin-vue-i18n:resource] Detected HTML in '格式为 <domain>:<resource>:<action>。' message.
  target message path: system.permissions.Code help
✗ Build failed in 262ms
```

我在 `nuxt build`（Nuxt 4.7.1 + i18n 10.8.0）里复现了这条错误（JSON 语言包）。`@intlify/vite-plugin-vue-i18n` 在 `.ts` 语言包上不报错，`.ts` 与 `.json` 的表现见下方勘误。

> **勘误（#62 retro）**：上述构建期失败只在 JSON/YAML 静态资源语言包上成立。`.ts` + `defineI18nLocale` 语言包不经 `validateMessages`，`nuxt generate` / `nuxt build` 以 0 退出，只在运行期由 `vue-i18n` 打 `Detected HTML in ...` 警告。因此 `.ts` 语言包的尖括号转义由 `frontend/scripts/check:i18n`（CI 的 `frontend` job）把关，构建期严格校验兜不住。

三种解法，按推荐度排序：

1. **改文案，用 Vue I18n 的 literal interpolation 转义尖括号**（最干净，保留严格校验）：

   ```ts
   export default {
     system: {
       permissions: {
         'Code help': "格式为 {'<'}domain{'>'}:{'<'}resource{'>'}:{'<'}action{'>'}。",
       },
     },
   }
   ```

   原理见 [Literal interpolation](https://vue-i18n.intlify.dev/guide/essentials/syntax.html#literal-interpolation)：*"Literal interpolation is useful for special characters in message format syntax, such as `{` and `}`"*。我实测该写法构建通过，渲染得到 `格式为 <domain>:<resource>:<action>。`。
   > 注意：只转义一部分**不够**，`detectHtmlTag` 会扫全文，必须把所有尖括号都转义。

2. **改用 HTML 实体** `&lt;domain&gt;`：构建通过，但渲染出来就是字面量 `&lt;domain&gt;`（Vue 模板不会二次解码插值文本），**不推荐**，除非确实想显示实体。

3. **关掉严格校验**：`i18n.compilation.strictMessage = false`。构建通过，代价是失去 XSS 风格护栏；对内部后台、且没有任何 `v-html` 插值场景，可接受。

> 项目里另外 4 条带 `{fields}` / `{field}` 的占位符文案（`globs-*.ts` 的 `Quick search placeholder` 等）**不会**触发该问题——`detectHtmlTag('通过{fields}模糊搜索')` 返回 `false`，只有尖括号才中招。

### 4.2 应用语言包与 Nuxt UI 语言包是两个体系

`@nuxtjs/i18n` **不会**替你翻译 Nuxt UI 的组件文案（分页的 `aria-label`、日历的月份名、`UApp` 的对话框按钮等）。这部分见 §5。

## 5. 与 Nuxt UI 自身 locale 的对接

### 5.1 4.12+ 自动跟随（推荐，零配置）

Nuxt UI 官方文档（[Internationalization (i18n)](https://ui.nuxt.com/docs/getting-started/integrations/i18n/nuxt)）：

> **Automatic locale `4.12+`** — When `@nuxtjs/i18n` is installed, the `App` component follows the current i18n locale. Only the Nuxt UI locales matching your `i18n.locales` are included, and each one is loaded when the app switches to it.

也就是说，只要：

```vue
<!-- app/app.vue -->
<template>
  <UApp>
    <NuxtPage />
  </UApp>
</template>
```

`UApp` 就会自动取当前 i18n locale 对应的 Nuxt UI locale。

**实现机制**（`@nuxt/ui@4.13.2` 模块源码，`hasNuxtModule('@nuxtjs/i18n')` 为真时注入插件模板）：

```js
nuxtApp.hook('i18n:beforeLocaleSwitch', ({ newLocale }) => load(newLocale))
nuxtApp.hook('i18n:localeSwitched', ({ newLocale }) => load(newLocale))
if (import.meta.client) {
  nuxtApp.hook('app:created', () => watch(() => unref(nuxtApp.$i18n?.locale), load, { immediate: true }))
}
nuxtApp.vueApp.provide(localeContextInjectionKey,
  computed(() => loaded[locales[unref(nuxtApp.$i18n?.locale)]]))
```

来源：`@nuxt/ui@4.13.2` 的 `dist/module.mjs` 中 `generateI18nPlugin()`（npm 包内实现，公开文档未展开细节）。

匹配规则是 `locales[].language` / `locales[].code` → Nuxt UI locale 文件名（`zh-CN` → `zh_cn`，`en` → `en`，`pt-BR` → `pt_br`）。我用模块内的 `resolveLocaleKey` 实测：

```
{"code":"zh-cn","language":"zh-CN"} -> zh_cn
{"code":"en","language":"en"}       -> en
```

> **所以 locale 建议写成 `code: 'zh-cn'` + `language: 'zh-CN'` 的组合**：`code` 给 i18n 用（可与旧项目保持一致），`language` 给 Nuxt UI 与浏览器探测用（BCP 47）。两个都写，匹配最稳。

### 5.2 本地实测

Nuxt 4.7.1 + `ssr: false` + `@nuxt/ui@4.13.2` + `@nuxtjs/i18n@10.8.0`，`UPagination` 首个按钮的 `aria-label`：

| locale | `aria-label` |
| --- | --- |
| `zh-cn` | `第一页` |
| `en` | `First page` |

切换后**无需任何手动绑定**即更新，且只加载对应的 Nuxt UI locale chunk。

### 5.3 何时需要手动 `locale` prop

- 想覆盖默认匹配（比如 `zh-Hant` 无对应文件，回退到 `en`）；
- 想在 Nuxt UI locale 上加自定义文案：

```vue
<script setup lang="ts">
import { extendLocale } from '@nuxt/ui/composables'
import { zh_cn } from '@nuxt/ui/locale'

const locale = extendLocale(zh_cn, {
  code: 'zh-CN',
  messages: { commandPalette: { placeholder: '搜索组件…' } },
})
</script>

<template>
  <UApp :locale="locale"><NuxtPage /></UApp>
</template>
```

来源：[Nuxt UI i18n](https://ui.nuxt.com/docs/getting-started/integrations/i18n/nuxt)、[`defineLocale`](https://ui.nuxt.com/docs/composables/define-locale)、[`UApp`](https://ui.nuxt.com/docs/components/app)。

- 日历 / 日期输入框的日期格式跟随 Nuxt UI locale 的 `code`（官方原文：*"Each locale has a `code` property ... that determines the date/time format"*）。
- 想同步 `<html lang>` 用 `useLocaleHead()`（[useLocaleHead](https://i18n.nuxtjs.org/docs/composables/use-locale-head)）；开了 `experimental.strictSeo` 则**不要**手动调用。

## 6. 单文件 vs 按 namespace 拆文件

### 6.1 现状盘点

| 项 | 数值 |
| --- | --- |
| locale 数 | 2（`zh-cn`、`en`） |
| 每语言 namespace 文件数 | 14（8 个页面级 + 6 个 common） |
| 每语言 key 数 | 211（另加 `globs-*.ts` 全局包 91 个） |
| 每语言原始体积 | ~14.4 KB（zh-cn）/ ~15.2 KB（en） |
| **每语言 gzip 后** | **~5.9 KB（zh-cn）/ ~4.6 KB（en）** |

（`zh-cn` / `en` 目录各 8 个文件，`common/zh-cn`、`common/en` 各 6 个；代码中 `$t` / `t()` 的静态 key 共 245 个、383 处引用。）

### 6.2 判断

**一个文件 per locale 是合理的**，理由：

1. **体量**：gzip 后不到 6 KB。相比 SPA 主 bundle（Nuxt UI 实测 client ~700 KB / ~198 KB gzip），可以忽略。一次额外请求换「零意外」是划算的。
2. **按路由懒加载的收益为零**：旧方案按路由拉 namespace，前提是 namespace 很多很大；14 个 namespace、每个十几条 key，拆分带来的网络收益远小于维护成本。
3. **消除「key 归属哪个文件」的隐式规则**：旧方案靠路径推导 namespace（`system/users.ts` → `system.users.*`），新增页面时容易漏配 `autoload.ts`。
4. **构建期可做完整性校验**：单文件让 `en` 与 `zh-cn` 的 key 集合可以逐条 diff，适合加 CI 门禁。

**若更看重可维护性，用 `files: [...]` 按领域拆、但全部启动时加载**，这是次优解：

```ts
i18n: {
  locales: [
    { code: 'zh-cn', language: 'zh-CN', files: ['zh-cn/common.ts', 'zh-cn/system.ts', 'zh-cn/pages.ts'] },
    { code: 'en',    language: 'en',    files: ['en/common.ts', 'en/system.ts', 'en/pages.ts'] },
  ],
}
```

它**不会**退化成按路由懒加载：切到某语言时该语言全部文件一次性（并行）加载。我在本地验证过 3 文件配置，切语言时 3 个 chunk 一起到齐，此后任何路由都不再加载翻译。代价只是请求数从 1 变 3（HTTP/2 下影响极小）。

> **不要**试图恢复「旧的按路由 lazy」：v10 没有这个能力，而且它正是本次要废弃的复杂性来源。

### 6.3 迁移注意：namespace 前缀要显式写入

旧代码按「文件路径 → 对象嵌套」自动生成前缀（`frontend/src/lang/index.ts` 的 `handleMsglist` / `mergeMessage`）。新方案没有这层魔法，**namespace 必须显式写进语言包对象**：

```ts
// 旧：frontend/src/lang/zh-cn/system/users.ts（顶层就是 key）
export default { username: '用户名', 'Full name': '姓名' }
// 使用时 $t('system.users.username')  ← 前缀由路径补上

// 新：i18n/locales/zh-cn.ts（前缀自己写）
export default {
  system: {
    users: { username: '用户名', 'Full name': '姓名' },
  },
}
```

**必须逐条核对的特殊前缀**（旧代码中 grep 到的高风险点）：

| 前缀 | 来源 | 处理 |
| --- | --- | --- |
| `system.*` | `zh-cn/system/*.ts`（58 处引用） | 显式嵌套 |
| `utils.*` | `common/zh-cn/utils.ts`（47 处） | 显式嵌套 |
| `layouts.*` | `globs-*.ts` 内的 `layouts` 子对象（33 处） | 已在全局包中，保持 |
| `pagesTitle.*` | `router/static.ts` **动态拼接** `` `pagesTitle.${name}` `` | 保持为 `pagesTitle` 子对象 |
| `403.*` / `404.*` | `common/{locale}/403.ts`、`404.ts`（key 为纯数字开头） | 显式写成 `'403': {...}` / `'404': {...}` |
| `el.*` | 来自 Element Plus 语言包，旧代码用 `Object.assign` 合并（`commonSearch/index.vue` 用了 `el.datepicker.startDate`） | Element Plus 不再存在，改为 Nuxt UI 等价能力或自建 key |

> `el.datepicker.*` 这两处是 Element Plus 残留，新基座里应删除或替换为 Nuxt UI 的 `InputDate` + 自身 locale，否则会变成 missing key。同理，旧 `lang/index.ts` 里合并的 `elementZhcnLocale` / `elementEnLocale` 不再需要。

> 另注：旧实现里 `home`、`login` 等文件内容本身是**扁平的**（`export default { 'Recent 1 Week Logins': ... }`），前缀由文件名补上；使用处确实写的是 `t('home.Recent 1 Week Logins')`、`t('login.Sign in')` 这种带文件名的形式（见 `views/home.vue`、`views/login.vue`）。因此迁移时**每个文件的对象要整体挂到同名 key 下**，不能把内容直接平铺到顶层。

> **扁平化会撞 key**：我在旧语言包里找到 9 组跨文件重名 key，例如 `Title`（`system/menus.ts`、`system/permissions.ts`、`common/utils.ts`、`globs-*.ts` 各一份）、`Code`、`Code placeholder`、`Name`、`username`、`Description`、`Icon`、`Loading`、`Please leave blank if not modified`。它们目前**不冲突**，是因为各自处在不同 namespace 下（`system.menus.Title` vs `system.permissions.Title`）。合成单文件时**必须保持嵌套**；一旦为了省事把内容平铺，这 9 组会互相覆盖，且不会有任何报错。

## 7. 结论与建议

1. **版本**：`@nuxtjs/i18n@10.8.0` + `nuxt@4.7.1` + `@nuxt/ui@4.13.2`。模块无 peer 依赖，Nuxt 4 在支持范围内。Node 需 ≥ 22.21（Nuxt 4 要求，与 i18n 无关）。
2. **`ssr: false` 是一等公民**：SPA 下模块强制走客户端 chunk loader，不请求 `messages.json`；历史上几个 SPA bug 均已修复。
3. **「整包」= 每语言一个（组）文件**：`lazy` 选项在 v10 已移除，没有「打进主 bundle」的开关。`file` / `files` 按需 dynamic import，切语言时整组并行加载，**不存在按路由懒加载**。
4. **语言切换纯响应式**：`setLocale()` 完成后文案立即更新，URL 不变（`no_prefix`），**可以删掉 `location.reload()`**。
5. **Nuxt UI 零配置跟随**：`UApp` 在 4.12+ 自动同步 `$i18n.locale`，日期与分页文案都跟着变；locale 建议 `code: 'zh-cn'` + `language: 'zh-CN'`。
6. **落地时必须处理 `strictMessage`**：`<domain>:<resource>:<action>` 会被判为 HTML 导致**构建失败**，需转义文案或关闭严格校验。
7. **结构**：当前体量下每语言单文件即可；若要保留领域结构，用 `files` 拆但全部启动时加载，不要试图恢复按路由懒加载。

## 附录：实测方法与可复现要点

验证项目：全新 Nuxt 4.7.1 项目，`ssr: false`，`@nuxtjs/i18n@10.8.0`，`@nuxt/ui@4.13.2`；`bun run nuxt build` + `nuxt preview` + Playwright（Chromium）驱动。

- 「无 messages.json 请求」：监听 `page.on('request')` 过滤 `_i18n` / `messages.json`，结果为空数组。
- 「无整页 reload」：切换前 `window.__marker = 'alive'`，切换后读回仍为 `'alive'`；`page.on('framenavigated')` 只记录到初始加载。
- 「chunk 加载时机」：记录 `request` 中 `.js` 文件名，对比切换前后的差集。
- 「Nuxt UI 跟随」：读取 `UPagination` 首按钮的 `aria-label`，`zh-cn` → `第一页`，`en` → `First page`。
- 「strictMessage 失败」：语言包里放 `格式为 <domain>:<resource>:<action>。`，`nuxt build` 报 `Detected HTML in ...` 并失败；改用 `{'<'}...{'>'}` 或 `compilation.strictMessage: false` 后构建通过。

## 参考来源

**@nuxtjs/i18n**

- [Lazy-load translations](https://i18n.nuxtjs.org/docs/guide/lazy-load-translations) — `file` / `files`、多文件合并顺序、`defineI18nLocale`
- [Options](https://i18n.nuxtjs.org/docs/api/options) — `langDir`、`locales`、`file`、`files`、`vueI18n`、`compilation`、`strategy`、`bundle`
- [Migration Guide](https://i18n.nuxtjs.org/docs/guide/migrating) — v10 移除 `lazy` 等
- [Routing Strategies](https://i18n.nuxtjs.org/docs/guide) — 4 种策略语义
- [Lang Switcher](https://i18n.nuxtjs.org/docs/guide/lang-switcher) — `setLocale()`、`switchLocalePath()`、`skipSettingLocaleOnNavigate`
- [Browser language detection](https://i18n.nuxtjs.org/docs/guide/browser-language-detection) — `detectBrowserLanguage`、cookie
- [Vue I18n Configuration](https://i18n.nuxtjs.org/docs/getting-started/vue-i18n) — `i18n.config.ts`、`locales` 只能放 `nuxt.config`
- [Vue I18n API](https://i18n.nuxtjs.org/docs/api/vue-i18n) — `setLocale()`、`loadLocaleMessages()`
- [defineI18nLocale](https://i18n.nuxtjs.org/docs/composables/define-i18n-locale) — loader 返回对象或 Promise
- [New features (v10)](https://i18n.nuxtjs.org/docs/guide/new-features) — `compactRoutes`、`optimizeMessageBundling`
- [Runtime config](https://i18n.nuxtjs.org/docs/api/runtime-config) — 可在运行期覆盖的选项
- 源码（v10.8.0）：[`src/runtime/shared/delivery.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/runtime/shared/delivery.ts)、[`src/template.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/template.ts)、[`src/runtime/context.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/runtime/context.ts)、[`src/runtime/plugins/i18n.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/runtime/plugins/i18n.ts)、[`src/runtime/utils.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/runtime/utils.ts)、[`src/runtime/shared/messages.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/runtime/shared/messages.ts)、[`src/runtime/routing/navigation.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/runtime/routing/navigation.ts)、[`src/module.ts`](https://github.com/nuxt-modules/i18n/blob/v10.8.0/src/module.ts)
- Issues/PR：[#3645](https://github.com/nuxt-modules/i18n/issues/3645)、[PR #3646](https://github.com/nuxt-modules/i18n/pull/3646)、[#4189](https://github.com/nuxt-modules/i18n/issues/4189)、[PR #4191](https://github.com/nuxt-modules/i18n/pull/4191)、[#3989](https://github.com/nuxt-modules/i18n/issues/3989)、[#2820](https://github.com/nuxt-modules/i18n/issues/2820)、[PR #3875](https://github.com/nuxt-modules/i18n/pull/3875)、[#4187](https://github.com/nuxt-modules/i18n/issues/4187)

**Vue I18n**

- [Message Format Syntax § Literal interpolation](https://vue-i18n.intlify.dev/guide/essentials/syntax.html#literal-interpolation) — `{'<'}...{'>'}` 转义
- [createI18n API](https://vue-i18n.intlify.dev/api/general.html) — `legacy`、`globalInjection` 默认值

**Nuxt UI**

- [Internationalization (i18n) — Nuxt](https://ui.nuxt.com/docs/getting-started/integrations/i18n/nuxt) — 自动 locale 跟随（4.12+）、`locale` prop、`extendLocale`
- [UApp](https://ui.nuxt.com/docs/components/app) — `locale` prop
- [`defineLocale`](https://ui.nuxt.com/docs/composables/define-locale) — 自定义 locale
- 源码：`@nuxt/ui@4.13.2` 的 `dist/module.mjs` 中 `generateI18nPlugin()`（npm 包内实现，公开文档未展开细节）
