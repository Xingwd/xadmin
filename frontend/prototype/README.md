# PROTOTYPE：后端菜单 → Nuxt 路由，两条路径并排对比

> **一次性原型，不合并、不打磨、无持久化。** 它回答的是票
> [#39](https://github.com/Xingwd/xadmin/issues/39) 的问题；结论见 [CONCLUSION.md](./CONCLUSION.md)。
> 分支：`prototype/menu-routing`（自 `rebuild/template-nuxt` @ `17960d0` 切出）。

## 一句话结论

**选 (a) catch-all**：一个 `app/pages/a/[...slug].vue`，按 slug 查后端菜单，再到显式注册表取 `() => import()` 的组件。
(b) 运行时 `addRoute` 能做，但其正确解等价于「在全局中间件里重写一遍路由解析时序」，不值得。

## 怎么跑

```bash
cd frontend
bun install        # 只装一次
bun run dev        # 默认 3000；本机 3100 可能被旧前端占用
```

浏览器打开 `http://localhost:3000/lab` 是控制台。

> 注意：Nuxt 在端口被占用时会**静默**改用下一个端口，探针脚本要对着实际端口跑。

## 目录

| 路径 | 是什么 |
| --- | --- |
| `app/pages/a/[...slug].vue` | **方案 (a)**：单个 catch-all，slug → 菜单 → 注册表 → 组件 |
| `app/pages/b.vue` | **方案 (b)** 的外壳页（显式 `name: 'b-shell'`，供 `addRoute(parent)` 挂子路由） |
| `app/middleware/prototype-b.global.ts` | (b) 的全局引导：`naive`（刻意出错的时机）与 `guarded` 两种模式 |
| `app/utils/protoBRouter.ts` | (b) 的菜单树 → 路由注册 |
| `app/utils/protoRegistry.ts` | 逻辑组件名 → `() => import()`，两条路共用，即 `component` 契约的雏形 |
| `app/prototype/views/` | **不在 `pages/` 下**的页面组件：证明它们只能被注册表/运行时注册引用 |
| `app/utils/protoMenus.ts` | 假菜单树（形状对齐 `UserMenuTreePublic`），含 tab / iframe / link 三种类型 |
| `app/pages/lab.vue` | 控制台：切身份、切 (b) 的引导模式、SPA 导航 / 硬刷新深链、实时探针日志 |
| `prototype/probes/*.mjs` | 真实 Chromium 探针与构建产物分析，`bun prototype/probes/01-runtime.mjs` |
| `prototype/CONCLUSION.md` | **结论**：实测矩阵、四条关键事实、`component` 契约、实现坑清单 |

## 假菜单

| code | 类型 | path | component（逻辑名） | 可见性 |
| --- | --- | --- | --- | --- |
| `system` | 目录 | `system` | — | 全部 |
| `system.users` | tab | `system/users` | `system.users` | `system:user:read` |
| `system.roles` | tab | `system/roles` | `system.roles` | `system:role:read` |
| `system.embedded` | iframe | `system/embedded` | —（存 `url`） | 全部 |
| `system.docs` | link | — | —（存 `url`） | 全部 |

`admin` 是 superuser（全可见），`viewer` 只有 `system:role:read`。

## 要观察的四件事

1. **代码分割**：`bun run generate && bun prototype/probes/04-chunks.mjs .output/public/_nuxt`
   —— 页面是否各自成 chunk、首包是否含页面代码。
2. **守卫时序**：`/lab` 切到 (b) 的 `naive` 与 `guarded`，看探针里 `hasUsersBefore/After`。
3. **硬刷新深链**：直接打开 `/a/system/users` 与 `/b/system/users`。
4. **404 语义**：切到 `viewer` 再访问 `/…/system/users`，两条路都应落到 404。
