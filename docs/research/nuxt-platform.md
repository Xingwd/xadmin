# 研究：Nuxt 与 Nuxt UI 的技术基座版本选型

> 对应 issue：[#28](https://github.com/Xingwd/xadmin/issues/28)
> 调研日期：2026-12-16
> 适用范围：新前端（`ssr: false` 的纯后台 SPA），需承载服务端驱动的大体量菜单 / CRUD 后台界面。
> 所有版本号均于调研当日通过 npm registry（`npm view <pkg> version` / `dist-tags`）与 GitHub Releases 实测，未引用二手博客。

---

## 结论速览（TL;DR）

| 问题 | 结论 | 一句话理由 |
| --- | --- | --- |
| Nuxt 3 还是 4 | **Nuxt 4**（`^4.7.1`） | Nuxt 3 已于 **2026-07-31 正式 EOL**，不再有 3.x 发布。 |
| Nuxt UI 3 还是 4 | **Nuxt UI 4**（`^4.13.2`） | v4 已 GA，且 **`@nuxt/ui-pro` 已废弃并整体并入免费开源的 `@nuxt/ui`**，不存在付费 Pro 依赖。 |
| 状态管理 | **Pinia 4 + `@pinia/nuxt`，全局 UI 态用 `useState`，服务端数据用 Pinia Colada** | Colada 有官方 Nuxt 模块 `@pinia/colada-nuxt`，与声明式表格 composable 契合度最高。 |
| 必须注意 | **Node.js 必须 ≥ 22.22.3** | 仓库当前本地 Node 为 v20.20.2，且 Node 20 已于 2026-04-30 EOL，**必须先升级**。 |

---

## 1. Nuxt 4 还是 Nuxt 3？

### 1.1 Nuxt 3 已经 EOL —— 这个选择已经被时间关掉

Nuxt 4.6 的官方发布公告中明确写道：

> "Nuxt 3 reached end-of-life on July 31, 2026, so there is no 3.x release alongside this one."
>
> —— [Nuxt 4.6 公告（nuxt/nuxt.com，content/blog/48.v4-6.md）](https://github.com/nuxt/nuxt.com/blob/main/content/blog/48.v4-6.md)

佐证（实测数据）：

- `npm view nuxt dist-tags` → `3x = 3.21.11`，而 `latest = 4.7.1`。
- Nuxt 3 最后一个 release 是 **v3.21.11，发布于 2026-08-05**，之后 3.x 分支只有文档类提交（最后一次文档提交为 2026-10-28）。
  参考：[nuxt/nuxt Releases](https://github.com/nuxt/nuxt/releases)、[3.x 分支提交历史](https://github.com/nuxt/nuxt/commits/3.x)。

对一个**全新项目**而言，从已 EOL 的大版本起步没有任何收益。**结论：选 Nuxt 4。**

### 1.2 Nuxt 4 当前的稳定度

| 项 | 实测值 | 来源 |
| --- | --- | --- |
| `latest` | **4.7.1**（2026-11-30 发布） | `npm view nuxt dist-tags`、[Releases](https://github.com/nuxt/nuxt/releases/tag/v4.7.1) |
| 4.x 是否长期维护 | 是；4.x 分支 2026-12-14 仍有实质修复提交 | [4.x 分支提交历史](https://github.com/nuxt/nuxt/commits/4.x) |
| Nuxt 5 状态 | **仅 `5.0.0-alpha.0`（2026-12-15，prerelease）** | `npm view nuxt dist-tags` → `5x = 5.0.0-alpha.0` |

也就是说：Nuxt 5 昨天才出第一个 alpha，**Nuxt 4 是当下唯一可用于生产的稳定主线**。

> 补充：Nuxt 5 的升级指南已在 `main` 分支文档中成形（[docs/1.getting-started/20.upgrade.md](https://github.com/nuxt/nuxt/blob/main/docs/1.getting-started/20.upgrade.md)），其中大量以"Nuxt 4 中的行为"作为对照基线，说明官方把 Nuxt 4 当作 Nuxt 5 的迁移起点。新项目落在 4.x 上，未来升级路径最短。

### 1.3 Vue / vue-router 版本要求

Nuxt 4.7.1 的依赖声明（`npm view nuxt@4.7.1 dependencies`）：

```
"vue": "^3.5.46"
"vue-router": "^5.5.3"
```

关键点：**Nuxt 4.4 起已把 vue-router 升到 v5**（实测：`nuxt@4.0.3` → `vue-router ^4.5.1`；`nuxt@4.3.1` → `^4.6.4`；`nuxt@4.4.2` → `^5.0.3`；`nuxt@4.4.8` → `^5.1.0`；`nuxt@4.7.1` → `^5.5.3`）。

vue-router 5 的官方定位对后台 SPA 极为友好：

> "Vue Router 5 is a _boring_ release, it merges unplugin-vue-router into the core package **with no breaking changes**."
>
> —— [vue-router v5.0.0 Release Notes](https://github.com/vuejs/router/releases/tag/v5.0.0)
>
> 同仓库 changelog 亦写明："If you are not using unplugin-vue-router, there are no breaking changes affecting you."
> —— [vuejs/router CHANGELOG.md](https://github.com/vuejs/router/blob/main/packages/router/CHANGELOG.md)

对本项目的意义：现有前端是**动态路由**（登录后按服务端菜单 `addRoute`），不走文件式路由，因此 vue-router 5 的变更**不构成风险**。

当前稳定版：`vue 3.5.47`、`vue-router 5.7.1`（均 2026-12 发布，实测 npm registry）。

### 1.4 对 SPA 有实际影响的 Nuxt 4 变更

`ssr: false` 在 Nuxt 4 中语义未变：

> "Whether to enable rendering of HTML… If set to `false` generated pages will have no content." 类型 `boolean`，默认 `true`。
>
> —— [Nuxt 4 `nuxt.config` 文档 · ssr](https://github.com/nuxt/nuxt/blob/4.x/docs/4.api/6.nuxt-config.md)

部署形态也未变：

> "…another way of using static hosting is to set the `ssr` property to `false`… The `nuxt generate` command will then output an `.output/public/index.html` entrypoint and JavaScript bundles like a classic client-side Vue.js application."
>
> —— [Nuxt 4 Deployment 文档](https://github.com/nuxt/nuxt/blob/4.x/docs/1.getting-started/18.deployment.md)

需要注意的 Nuxt 4 具体差异（均出自 [Nuxt 4 迁移指南](https://github.com/nuxt/nuxt/blob/4.x/docs/1.getting-started/20.upgrade.md)）：

1. **目录结构**：新项目默认 `srcDir` 为 `app/`，`serverDir` 为 `<rootDir>/server`，新增 `shared/`。issue 里提到"不需要 Nuxt 4 的 `app/` 目录约定"——实际上这是**默认值**，新项目直接接受即可，无需额外配置。
2. **SPA loading screen DOM 位置变化**：`ssr: false` 时 loading 模板从 `#__nuxt` 内部移到其**外部**，且路径由 `~/app/spa-loading-template.html` 变为 `~/spa-loading-template.html`。若用 CSS 选择器定位它需要相应调整（可用 `app.spaLoaderTag` / `app.spaLoaderAttrs` 配置）。
3. **`useState` 清除行为**：`clearNuxtState` 会恢复默认值而非置空（"Respect defaults when clearing `useState`"）。
4. **`useAsyncData` / `useFetch`**：`data`/`error` 有默认值、`pending` 语义对齐、浅层响应式（shallow data reactivity）等多项变更。**本项目主要用 Pinia Colada 取数，这条影响面小。**
5. **Unhead v2**：head 管理升级，若自建 SEO/meta 封装需注意。

---

## 2. Nuxt UI v4 还是 v3？

### 2.1 v4 已 GA，且 Pro 已被彻底吸收（**关键结论：没有付费依赖**）

这是本 issue 里最关键的问题，结论非常明确：

> "Nuxt UI v4 marks a major milestone: **Nuxt UI and Nuxt UI Pro are now unified into a single, fully open-source and free library.** You now have access to **125+ production-ready components, all available in the `@nuxt/ui` package**."
>
> —— [Nuxt UI 官方迁移指南](https://ui.nuxt.com/docs/getting-started/migration)

官方 release note 同样表述：

> "a major milestone that unifies Nuxt UI and Nuxt UI Pro into a single, fully open-source library… **Complete access to all components, including those previously exclusive to Pro**"
>
> —— [nuxt/ui v4.0.0 Release](https://github.com/nuxt/ui/releases/tag/v4.0.0)

公司层面的原因也写明了：

> "Following NuxtLabs joining Vercel in July, we're now able to offer 100+ production-ready components and a complete Figma Kit available for free to everyone."
>
> —— [同上 release](https://github.com/nuxt/ui/releases/tag/v4.0.0)；另见 [Nuxt UI v4 公告](https://github.com/nuxt/nuxt.com/blob/main/content/blog/39.nuxt-ui-v4.md)

**独立验证（不依赖官方措辞）：**

- `npm view @nuxt/ui-pro deprecated` 返回：
  `"@nuxt/ui-pro is now part of @nuxt/ui. See https://ui.nuxt.com/docs/getting-started/migration"`
- `@nuxt/ui-pro` 的 `latest` 停在 **3.3.7**（2025-10-23），而 `@nuxt/ui` 已到 **4.13.2**（2026-12-10）——Pro 包已停止演进，`@nuxt/ui` v4.0.0 GA 于 **2025-09-23**。
- 许可证实测：`@nuxt/ui` → **MIT**；`@nuxt/ui-pro` → 已 deprecated。

> ⚠️ **给开源仓库的结论**：**不存在"关键组件被锁在付费 Pro 里"的问题**。历史上的 Pro 组件（`DashboardSidebar`、`PageHeader`、`PricingTable` 等）现在全部在 MIT 的 `@nuxt/ui` 中。v4 是**唯一**正确选择——v3 + Pro 反而是更贵的旧路径。

### 2.2 组件覆盖面（针对后台场景逐一核对）

从 [Nuxt UI llms.txt 全量组件索引](https://ui.nuxt.com/llms.txt) 实测统计，v4.13.1 文档列出 **135 个组件页**。issue 点名的后台必备组件全部具备：

| 后台需求 | Nuxt UI v4 组件 | 说明 |
| --- | --- | --- |
| 数据表格 | `UTable` | 基于 **TanStack Table v8**，支持排序/过滤/分页/行选择/展开/分组/固定列/虚拟滚动（[Table 文档](https://ui.nuxt.com/docs/components/table)） |
| 表单 + 校验 | `UForm` / `UFormField` | 通过 Standard Schema 接 Zod / Valibot / Yup / Joi / Superstruct |
| 模态 | `UModal`、`USlideover`、`UDrawer`、`UPopover` | 另有命令式 `useOverlay` |
| 通知 | `UToast` + `useToast` | 命令式 API |
| 下拉 | `UDropdownMenu`、`UContextMenu`、`USelectMenu`、`UCommandPalette` | |
| 分页 | `UPagination` | |
| 树 | `UTree` | 层级数据，菜单树可直接用 |
| 其他后台刚需 | `UDashboardGroup` / `UDashboardSidebar` / `UDashboardPanel` / `UDashboardToolbar`、`UBreadcrumb`、`UTabs`、`UTimeline`、`UCalendar`、`UFileUpload`、`UInputTags`、`UStepper`、`USplitter`、`UScrollArea` | 官方还提供整套 [Dashboard 模板教程](https://ui.nuxt.com/templates/dashboard)（含可折叠侧边栏、数据表、Zod 校验表单、Slideover 收件箱、快捷键） |

> 注意：v4 相对 v3 有少量重命名，迁移时需替换（[迁移指南](https://ui.nuxt.com/docs/getting-started/migration)）：
> `UButtonGroup` → `UFieldGroup`；`UPageMarquee` → `UMarquee`；移除 `UPageAccordion`（改用 `UAccordion`）；
> 表单 `v-model.nullify` → `v-model.nullable`；`UForm` 嵌套表单需显式 `nested` + `name`。
> **新项目从零开始，不受这些影响。**

### 2.3 版本约束

- Nuxt UI v4 **要求 Nuxt ≥ 4.1**。实测源码 [src/module.ts](https://github.com/nuxt/ui/blob/main/src/module.ts) 中声明 `compatibility: { nuxt: '>=4.1.0' }`；迁移文档亦写明 "Nuxt UI v4 requires Nuxt 4.1 or later"。
- 依赖 Tailwind CSS **v4**（`peerDependencies.tailwindcss: "^4"`，实测 4.3.5）。
- `engines.node`: `^20.19.0 || >=22.12.0`（实测 `npm view @nuxt/ui@4.13.2 engines`）。
- `@nuxt/icon`、`@nuxt/fonts`、`@nuxtjs/color-mode` 由模块**自动注册**，无需手动加入 `modules`（[安装文档](https://ui.nuxt.com/docs/getting-started/installation/nuxt)）。
- **颜色 token 是运行期注入的**（#63 实测，Nuxt UI 4.13.2 + Nuxt 4.7.1 + `ssr: false`）：`--ui-color-*` 由 `@nuxt/ui` 的 colors 插件在客户端生成并写入 `<style id="nuxt-ui-colors">`，静态 CSS 里只有 `--color-old-neutral-*` 和语义变量引用；应用 JS 执行前 `--ui-bg` / `--ui-text` 等尚未定义，暗色偏好下浏览器会先按亮色画一帧。根元素声明 `color-scheme: light` / `html.dark { color-scheme: dark }` 可让首帧画布直接是暗色，这是 #42「不写 `html.dark` 覆盖」的唯一例外（只管画布 `color-scheme`，不覆盖任何主题变量）。
- **主题配置分两层**：`app/app.config.ts` 的 `ui.colors` 映射语义色（`primary: 'blue'` / `neutral: 'slate'`），`nuxt.config.ts` 的 `colorMode: { preference: 'system', fallback: 'light' }` 定三态默认值；偏好由 `@nuxtjs/color-mode` 存 `localStorage` 的 `nuxt-color-mode`，内联脚本在首屏前挂 `.dark`。实现与规则见 `frontend/README.md`。

---

## 3. 状态管理：`@pinia/nuxt` vs `useState` vs Pinia Colada

### 3.1 Nuxt 官方立场：不强制，Pinia 是"官方推荐"

> "Nuxt is not opinionated about state management… There are multiple integrations with the most popular state management libraries, including: **Pinia — the official Vue recommendation**"
>
> —— [Nuxt 4 State Management 文档](https://github.com/nuxt/nuxt/blob/4.x/docs/1.getting-started/13.state-management.md)

同一文档也给出 `useState` 的正确定位：

- `useState` 是 **SSR 友好的 `ref` 替代品**，靠唯一 key 跨组件共享，值必须可 JSON 序列化。
- 最佳实践是封装成 `const useX = () => useState('x')`，**不要**在 `<script setup>` 外定义 `ref()`。
- 官方示例中，需要异步初始化的全局 store 恰恰是**用 Pinia store + `callOnce`**。

### 3.2 推荐分层（本项目结论）

| 状态类型 | 推荐 | 理由 |
| --- | --- | --- |
| 服务端数据（列表、详情、CRUD 结果） | **Pinia Colada**（`useQuery` / `useMutation`） | 缓存、去重、GC、乐观更新、SWR 全内置；与现有 `useQuery`/`useMutation` 心智一致 |
| 跨页业务状态（当前用户、权限集合、已注册路由） | **Pinia store**（`@pinia/nuxt`） | 需要 action / getter / 插件（如持久化） |
| 纯组件树内共享的轻量 UI 态 | **`useState`** | 零依赖，够用即可 |

### 3.3 Pinia Colada 有官方 Nuxt 模块 —— 已实测确认

- 包名：**`@pinia/colada-nuxt`**，`latest = 1.2.1`（2026-10-30），MIT。
- `peerDependencies`: `@pinia/colada >=1.4.9`；`@pinia/colada-devtools ^2.1.0`（**可选**，`peerDependenciesMeta.optional = true`）。
- 依赖 `@nuxt/kit ^4.6.2`（即面向 Nuxt 4）。

官方 Nuxt 集成文档还给出了一张**直接回答本 issue**的取舍表：

> | 维度 | Nuxt 原生 (`useFetch`/`useAsyncData`) | Pinia Colada |
> | --- | --- | --- |
> | 适用 | 简单的页面级数据 | 复杂的应用级状态 |
> | 缓存 | 需手动 `getCachedData` | 自动 + 去重 + GC |
> | Mutation | 手动 | 内置 `useMutation` |
> | 乐观更新 | 手动 | 内置 |
> | 作用域 | 页面（prop drilling） | 任意组件 |
> | SWR | 手动 | 内置 |
>
> "When to use Pinia Colada: Data shared across multiple components or pages… automatic cache invalidation and garbage collection… parallel requests… cache persistence… **Complex apps with lots of interdependent data**"
>
> —— [pinia-colada docs/nuxt.md](https://github.com/posva/pinia-colada/blob/main/docs/nuxt.md)

后台管理系统的典型特征（一个列表页 + 详情页 + 编辑弹窗共享同一份实体数据、CRUD 后需失效列表缓存）**正好落在 Colada 的优势区间**，而非 `useFetch` 的适用范围。

### 3.4 Pinia 4 的两个迁移注意点

`pinia` 当前 `latest = 4.1.0`（2026-10-14）。官方 release note：

> "Pinia 4 contains only technically breaking changes: **ESM only** and upgrading `@vue/devtools-api` which **now must be installed alongside pinia**."
>
> —— [pinia v4.0.0 Release](https://github.com/vuejs/pinia/releases/tag/v4.0.0)

实测确认：`pinia@4.1.0` 的 `peerDependencies` 含 `"@vue/devtools-api": "^8.2.1"`，且 `peerDependenciesMeta["@vue/devtools-api"].optional = **false**`。
→ **必须显式安装 `@vue/devtools-api@^8.2.1`**，否则会有 peer 警告。

现有前端用的是 `pinia ^2.3.0` + `@pinia/colada ^0.13.8`，与新基座跨了两个大版本；但**新项目从零起步，直接上 Pinia 4 即可**，无需迁移路径。

---

## 4. `package.json` 依赖清单草案

> 所有版本号均为 2026-12-16 实测 `npm view <pkg> version` 的结果。
> 参照官方 [Dashboard 模板真实 package.json](https://github.com/nuxt-ui-templates/dashboard/blob/main/package.json) 的取舍。

```jsonc
{
  "name": "xadmin-frontend",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "nuxt dev",
    "build": "nuxt build",
    "generate": "nuxt generate",
    "preview": "nuxt preview",
    "postinstall": "nuxt prepare",
    "typecheck": "nuxt typecheck"
  },
  "dependencies": {
    "nuxt": "^4.7.1",
    "@nuxt/ui": "^4.13.2",
    "tailwindcss": "^4.3.5",

    "@nuxtjs/i18n": "^10.8.0",

    "pinia": "^4.1.0",
    "@pinia/nuxt": "^1.0.3",
    "@vue/devtools-api": "^8.2.1",
    "@pinia/colada": "^2.0.3",
    "@pinia/colada-nuxt": "^1.2.1",

    "@vueuse/nuxt": "^15.1.0",
    "@vueuse/core": "^15.1.0",

    "zod": "^4.6.7",
    "@iconify-json/lucide": "^1.2.166"
  },
  "devDependencies": {
    "typescript": "^6.0.3",
    "vue-tsc": "^3.4.2",
    "@nuxt/eslint": "^1.17.0",
    "eslint": "^10.17.0"
  }
}
```

### 4.1 逐项说明与依据

| 包 | 版本 | 依据 / 备注 |
| --- | --- | --- |
| `nuxt` | `^4.7.1` | 当前 `latest`；Nuxt 3 已 EOL。**`engines.node` = `^22.22.3 \|\| ^24.15.0 \|\| >=26.0.0`** |
| `@nuxt/ui` | `^4.13.2` | 当前 `latest`；MIT；含原 Pro 全部组件；要求 Nuxt ≥ 4.1 |
| `tailwindcss` | `^4.3.5` | Nuxt UI v4 的 `peerDependency` 为 `^4`，必须显式安装 |
| `@nuxtjs/i18n` | `^10.8.0` | 当前 `latest`；v10 起升级到 `vue-i18n` v11，并"Improved Nuxt 4 Support"（[v10.0.0 Release](https://github.com/nuxt-modules/i18n/releases/tag/v10.0.0)） |
| `pinia` | `^4.1.0` | 当前 `latest`；注意 ESM only |
| `@pinia/nuxt` | `^1.0.3` | `peerDependencies.pinia = ^4.1.0`；模块声明 `compatibility.nuxt = '^3.15.0 \|\| ^4.0.0 \|\| ^5.0.0'` |
| `@vue/devtools-api` | `^8.2.1` | **Pinia 4 的必需 peer**（非 optional） |
| `@pinia/colada` | `^2.0.3` | 当前 `latest` |
| `@pinia/colada-nuxt` | `^1.2.1` | 官方 Nuxt 模块，依赖 `@nuxt/kit ^4.6.2` |
| `@vueuse/nuxt` / `@vueuse/core` | `^15.1.0` | `peerDependencies.nuxt` 含 `^4.0.0-0`；现有前端已依赖 `@vueuse/core` |
| `zod` | `^4.6.7` | `UForm` 校验；`@nuxt/ui` peer 为 `^3.24.0 \|\| ^4` |
| `@iconify-json/lucide` | `^1.2.166` | 官方建议本地安装图标集合（[Icons 文档](https://ui.nuxt.com/docs/getting-started/integrations/icons/nuxt)） |
| `typescript` | `^6.0.3` | **不用 npm 的 `latest`（7.0.2）**：Nuxt 4.7.1 自身开发依赖为 `6.0.3`，官方 Dashboard 模板亦为 `^6.0.3`；`@nuxt/ui` peer 接受 `^5.6.3 \|\| ^6 \|\| ^7` |
| `vue-tsc` | `^3.4.2` | 与 TS6 兼容（peer `>=5.0.0`） |
| `@nuxt/eslint` | `^1.17.0` | 当前 `latest`；peer `eslint: ^9 \|\| ^10` |
| `eslint` | `^10.17.0` | 与官方 Dashboard 模板一致 |

> **不需要显式声明**：`vue`、`vue-router`（由 `nuxt` 传递依赖管理，Nuxt 4.4+ 为 vue-router 5）、`vue-i18n`（`@nuxtjs/i18n` 传递依赖，`^11.4.25`）、`@nuxt/icon` / `@nuxt/fonts` / `@nuxtjs/color-mode`（`@nuxt/ui` 自动注册）。

### 4.2 TypeScript 版本的一个坑

npm 上 `typescript` 的 `dist-tags.latest` 已经是 **7.0.2**（TypeScript 7 已 GA），但：

- `nuxt@4.7.1` 的开发依赖是 `typescript: "6.0.3"`（实测 `npm view nuxt@4.7.1 devDependencies`）。
- 官方 Dashboard 模板用 `"typescript": "^6.0.3"`（[源码](https://github.com/nuxt-ui-templates/dashboard/blob/main/package.json)）。
- `@nuxt/ui` 的 peer 允许 `^5.6.3 || ^6 || ^7`。

**建议钉 `^6.0.3`**，与 Nuxt 官方基线保持一致；TS7 虽已发布，但生态（`vue-tsc`、`@nuxt/eslint`）的验证以官方模板为准。

### 4.3 `nuxt.config.ts` 骨架

```ts
export default defineNuxtConfig({
  modules: [
    '@nuxt/ui',
    '@nuxtjs/i18n',
    '@pinia/nuxt',
    '@pinia/colada-nuxt',
    '@vueuse/nuxt',
  ],
  ssr: false,                     // 纯后台 SPA
  css: ['~/assets/css/main.css'], // 内含 @import "tailwindcss"; @import "@nuxt/ui";
  devtools: { enabled: true },
  i18n: { /* locales / defaultLocale / strategy */ },
})
```

CSS 入口按官方要求写（[安装文档](https://ui.nuxt.com/docs/getting-started/installation/nuxt)）：

```css
@import "tailwindcss";
@import "@nuxt/ui";
```

---

## 5. 阻塞项与风险（必须在上手前处理）

1. **🔴 Node.js 版本不够（硬阻塞）**
   - `nuxt@4.7.1` 的 `engines.node` = `^22.22.3 || ^24.15.0 || >=26.0.0`。
   - 本机实测 `node --version` = **v20.20.2**，**不满足**。
   - 且 Node 20 已于 **2026-04-30 EOL**（[nodejs/Release schedule.json](https://github.com/nodejs/Release/blob/main/schedule.json)）。建议直接用 **Node 24 LTS**（`lts` 2025-10-28，`end` 2028-04-30）。
   - 现有前端 Docker 镜像 / CI / `scripts/setup-worktree.sh` 需同步升级 Node 基线。

2. **🟡 这是"重写"而非"迁移"**
   - 现有 `frontend/` 是 Vite + Element Plus + vue-router + `@hey-api/client-axios`。
   - Nuxt UI 的组件 API（`UTable` 基于 TanStack Table、`UForm` 基于 Standard Schema）与 Element Plus **完全不同**，表格 / 表单 / 权限指令需重写。
   - 动态路由需改为 Nuxt 的 `router.options.ts` 或运行时 `addRoute`（vue-router 5 本身无破坏性变更，此点风险低）。

3. **🟡 菜单 / 权限的 Nuxt 化**
   - AGENTS.md 记录前端用 `v-permission` 指令。Nuxt 下需注册为 plugin（`app/plugins/permission.ts`），并确保 SPA 模式下首屏前完成权限拉取。

4. **🟢 `@nuxt/ui-pro` 不在依赖里，且不应被引入**
   - 任何文档 / 教程若还让你装 `@nuxt/ui-pro` 或配 `uiPro` 键，均为 v3 时代的过期信息。

---

## 6. 一手来源清单

**Nuxt 框架**

- Nuxt 4 迁移指南（4.x 分支）：https://github.com/nuxt/nuxt/blob/4.x/docs/1.getting-started/20.upgrade.md
- Nuxt 4 状态管理：https://github.com/nuxt/nuxt/blob/4.x/docs/1.getting-started/13.state-management.md
- Nuxt 4 `nuxt.config`（`ssr` 项）：https://github.com/nuxt/nuxt/blob/4.x/docs/4.api/6.nuxt-config.md
- Nuxt 4 部署（`ssr: false` 静态 SPA）：https://github.com/nuxt/nuxt/blob/4.x/docs/1.getting-started/18.deployment.md
- Nuxt 3 EOL 声明：https://github.com/nuxt/nuxt.com/blob/main/content/blog/48.v4-6.md
- Nuxt Releases：https://github.com/nuxt/nuxt/releases

**Nuxt UI**

- v3 → v4 迁移指南（Pro 并入声明）：https://ui.nuxt.com/docs/getting-started/migration
- v4.0.0 Release Notes：https://github.com/nuxt/ui/releases/tag/v4.0.0
- Nuxt UI v4 公告：https://github.com/nuxt/nuxt.com/blob/main/content/blog/39.nuxt-ui-v4.md
- 安装文档：https://ui.nuxt.com/docs/getting-started/installation/nuxt
- 全量组件索引：https://ui.nuxt.com/llms.txt
- Table 组件：https://ui.nuxt.com/docs/components/table
- Tree 组件：https://ui.nuxt.com/docs/components/tree
- i18n 集成：https://ui.nuxt.com/docs/getting-started/integrations/i18n/nuxt
- Icons 集成：https://ui.nuxt.com/docs/getting-started/integrations/icons/nuxt
- 模块兼容性声明：https://github.com/nuxt/ui/blob/main/src/module.ts
- Dashboard 模板：https://ui.nuxt.com/templates/dashboard ／ https://github.com/nuxt-ui-templates/dashboard

**Pinia / Colada**

- Pinia 4 Release：https://github.com/vuejs/pinia/releases/tag/v4.0.0
- Pinia Nuxt 模块兼容性：https://github.com/vuejs/pinia/blob/v3/packages/nuxt/src/module.ts
- Pinia Colada Nuxt 集成：https://github.com/posva/pinia-colada/blob/main/docs/nuxt.md

**其他**

- `@nuxtjs/i18n` v10.0.0 Release：https://github.com/nuxt-modules/i18n/releases/tag/v10.0.0
- vue-router v5.0.0 Release：https://github.com/vuejs/router/releases/tag/v5.0.0
- Node.js 发布计划：https://github.com/nodejs/Release/blob/main/schedule.json

**版本实测方式**：`npm view <pkg> version` / `npm view <pkg> dist-tags` / `npm view <pkg> peerDependencies` / `npm view <pkg> engines`，以及 `https://registry.npmjs.org/<pkg>` 的 `time` 字段（用于发布日期）。
