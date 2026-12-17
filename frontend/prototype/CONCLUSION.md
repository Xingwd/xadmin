# 结论：后端菜单 → Nuxt 路由，选 (a) catch-all

> 原型票 [#39](https://github.com/Xingwd/xadmin/issues/39)。分支 `prototype/menu-routing`（不合并）。
> 本文是这次实测的结论，原型代码本身在同一分支 `frontend/prototype/` 与 `frontend/app/{pages,utils,composables}/` 下。

## 一句话

**选 (a)：一个 `app/pages/[...slug].vue` catch-all，按 slug 查后端菜单，再到显式注册表里取 `() => import()` 的组件。**

(b) 运行时 `addRoute` 也能做成，但它的正确实现 ≡ 「在全局中间件里等菜单加载完再放行」，
等于自己重写了一遍 Nuxt 路由的生命周期，而 (a) 把这件事交给路由匹配本身。
唯一的代价（首次进页面多一层组件解析）远小于 (b) 的时序复杂度。

## 实测矩阵

环境：Nuxt 4.7.1 / Nuxt UI 4.13.2 / `ssr: false`，真实 Chromium（headless shell 1208），脚本见 `prototype/probes/`。

| 场景 | (a) catch-all | (b) addRoute（naive） | (b) addRoute（guarded） |
| --- | --- | --- | --- |
| 硬刷新深链 `/system/users` | ✅ 直接命中，`挂载次数=1` | ❌ Nuxt 内置 404 页 | ✅ 中间件先注册后 `navigateTo` 一次，命中 |
| SPA 登录后跳转 | ✅ | ❌ 同样 404 | ✅ |
| 未注册路径 | ✅ 菜单未命中 → 页面内 404 提示 | — | ✅ `middleware-unresolvable` → `/404?from=…` |
| 受限用户访问无权限菜单 | ✅ 菜单里没有 → 404 | — | ✅ 注册表里没有 → 404 |
| iframe 菜单 | ✅ `menu_item_type === 'iframe'` → 渲染 `<iframe :src>` | ✅ 注册一条挂 `IframeView` 的路由，`props: { url }` | 同左 |
| link（外链）菜单 | 两条路一致：进 router 之前就被侧栏拦掉，`<a target=_blank>` 直接开新标签 | 同左 | 同左 |
| 首包是否含页面代码 | ✅ 否（`() => import()` 全部独立 chunk） | ✅ 否 | ✅ 否 |

## 四条关键事实（每条都有实测依据）

### 1. 代码分割：两条路都真做得到，但机制不同

构建产物（`bun run generate`）里：

- **页面组件各自成 chunk**：`UserView` → `BGh1Vd1I.js`（906 B），`RoleView` → `wupQERJT.js`；
  入口 `CkAXLIs1.js`（418 KB）里**没有**任何 `__name:\`UserView\`` 定义。
- (a) 的注册表在入口里长得是 `"system.users": () => kh(() => import('./BGh1Vd1I.js'), [], import.meta.url)`，
  **懒加载机制与 (b) 完全相同**。`component` 契约无论选哪条路，都必须是「静态可分析的动态 import」。
- **反例（(a) 的静态字符串分发）**：把页面 `import` 进 catch-all、再按字符串选组件，打包器**不会**把它们塞进首包——
  而是生成「catch-all chunk → 静态 import 页面 chunk」的边，代价是进 catch-all 时**同步**拉全部页面 chunk。
  首包体积不变（418 377 B vs 418 235 B），但永远拿不到「进哪个页面才加载哪个 chunk」。**不要这么做。**

### 2. 守卫时序：(b) 的唯一正确解就是自己重写一遍路由生命周期

`naive` 模式（在页面 `onMounted` 里注册，等价于旧代码 `watch(currentUser)` 的时机）在硬刷新深链时：

```
middleware-enter  { to: "/b/system/users", mode: "naive", matchedName: "", hasUsers: false }
→ Nuxt 内置 404 页，SPA 内无自救路径
```

`guarded` 模式（全局中间件里 `await boot()` 完再放行）能成，但代价是每条 `/b/**` 请求都要：
先等一次菜单 HTTP（实测 253 ms）→ `addRoute` → **再** `navigateTo` 同一路径（因为首次匹配已经落空），
日志里是一次 `middleware-rescue` 加一次额外导航。这是一个必然的双跳，且要在生产里维护「未解析就从 404 救回」
这类只有 (b) 才需要的逻辑。

旧项目用 `/loading/:to` 把目标路径编码进 params 绕开的正是这个问题；在 Nuxt 里的等价物就是上面这套。

### 3. 404 语义：两条路都能做到，但 (a) 是「数据决定」，(b) 是「注册表决定」

后端已按权限过滤菜单，所以：

- (a)：`slug` 在扁平化菜单里查不到 → 渲染 404。**唯一真相是后端返回的菜单树**，前端没有第二份判断。
- (b)：菜单转成路由注册，未注册 → 路由不存在 → 404。语义相同，但中间多一层「注册表是否与菜单一致」
  的一致性要求（漏注册 = 假 404）。实测中我把子路由写成绝对路径，`addRoute(parent)` 静默忽略父前缀，
  路由注册到了 `/system/users` 而不是 `/b/system/users`，页面正常但深链 404——这类错误 (a) 结构上不会发生。

### 4. iframe / 外链：两条路都能表达，但 (a) 更直接

- `iframe`：后端存 `url` 不存 `component`。(a) 在 catch-all 里 `v-if="menu_item_type === 'iframe'"` 直接渲染；
  (b) 需要为它注册一条挂固定组件、`props: { url }` 的路由——同一件事，多一次注册。
- `link`：**不进 router**。侧栏渲染成 `<a target="_blank">`，两条路一致。这也回答了「外链菜单的路由语义」：
  它本来就不该有路由。

## 胜出方案：(a)，以及它的 `component` 契约

### 契约

`Menu.component` 存**逻辑组件名**，与菜单 `code` 同域（推荐直接等于 `code`，见 #40 的命名规则讨论），
前端维护一张**静态、可被打包器分析**的注册表：

```ts
// app/utils/menu-components.ts —— 唯一一处把「逻辑名」翻译成「文件」
export const MENU_COMPONENTS = {
  'system.users': () => import('~/views/system/users/index.vue'),
  'system.roles': () => import('~/views/system/roles/index.vue'),
  // …
} satisfies Record<string, () => Promise<{ default: Component }>>
```

- **必须是字面量路径的 `() => import()`**：`import(variable)` 打包器无法分析，会退化成运行时解析或整包引入。
- **注册表与后端清单的一致性**：这是 #40 要回答的问题。原型的经验是「注册表在前端手写、后端只存字符串」，
  缺一个键时的失败模式是**页面级 404 提示**（(a) 已把这条做成显式分支），不是白屏。
- **不再需要** `import.meta.glob`：`() => import()` 的字面量写法已经给出了同样的懒加载与 chunk 切分，
  而且比 glob 的「路径字符串 → 组件」映射更早暴露拼写错误（TS 会报错）。

### 为什么不是 (b)

(b) 的所有失败模式都来自「路由存在性是一个运行时状态」，而 Nuxt 的文件路由把「路由存在性」做成了编译期事实。
要 (b) 正确，就得在全局中间件里重建一遍「解析前注册」的时序，并且永远保留一次「404 救回」的双跳。
旧项目为此引入 `/loading/:to` 这个专用路由；(a) 不需要它的任何等价物。

## 原型里踩到的、实现时必须知道的坑

1. **`addRoute(parentName)` 的子路由路径必须相对**。绝对路径会静默忽略父级前缀。
2. **自动导入只扫 `app/composables/`、`app/utils/` 顶层文件**（或子目录的 `index.ts`）。
   原型最初把模块放进 `prototype/` 子目录，全部 `is not defined`。
3. **不要在模块顶层调用 `useState`/`useCookie`**：导入时没有 Nuxt 实例，报 E1001。
   必须包在函数里惰性取。
4. **`useAsyncData` 的 `status` 在模板里是拆包后的字符串**，写 `status.value` 会类型报错。
5. **(a) 的 catch-all 需要把目录节点也放进扁平索引**（如果目录本身可点），原型只索引 `tab`/`iframe` 叶子。
6. **开发端口**：本机 3100 被旧 Vue 前端占用，原型因此用 3200；Nuxt 在端口被占时会静默改用 3000，
   探针脚本会打到错误的应用上。

## 对下游票的输入

- **#40（`component` 契约与图标迁移）**：逻辑组件名建议直接等于菜单 `code`；注册表是前端手写、静态 `import()`；
  后端只管存字符串，不维护组件清单（清单的权威是注册表文件本身，缺键 = 页面级 404，可被 e2e 捕获）。
  图标 `i-*` 与组件名可以放进同一次数据迁移，因为两者都只改 `Menu` 表的两个字符串列。
- **#46（Playwright 重写）**：(a) 的路由语义让 e2e 可以用**真实深链**（`page.goto('/system/users')`）测硬刷新，
  不需要为 (b) 的双跳写特殊等待。
- **#45（`USelectMenu` 远程搜索）**：与路由方案无关，不受影响。
