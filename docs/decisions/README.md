# 重建期决策票索引

spec #49 的已关闭决议票按主题速查（每条含票号，详情用 `gh issue view <号> --json comments --jq '.comments[].body'`）。

- #40 菜单 `component` 契约（逻辑组件名 = `code`）与图标迁移（lucide `i-lucide-*` 本地打包）
- #39 菜单 → 路由：选 catch-all（`app/pages/[...slug].vue`）+ 静态注册表
- #34 多标签页导航：右键/尾部下拉/全屏，KeepAlive 代际 key（`${menuCode}#${generation}`，max 8）
- #33 前端权限门控唯一入口 `usePermission()`（隐藏非禁用；superuser 通配 `*` 就地判断）
- #31 生成的 API 客户端落点与插件方式（`@hey-api/client-fetch`、`frontend/app/client`、401/403 拦截器）
- #42 暗色模式三态与 Nuxt UI token（`UColorModeSelect`、`app.config.ts`）
- #43 用户管理页金标准解剖（页面结构、URL 同步、弹窗与权限码）
- #44 角色↔权限树（原生 `UTree`、判别联合过滤组节点、整体替换、三态守卫）
- #45 角色/菜单选择控件（`USelectMenu` 全量加载 + 本地过滤，内联不抽组件）
- #46 Playwright 重写策略（可访问性优先、仅组合控件补 `data-testid`、9 个 spec）
- #36 摘除 `generate-client` 钩子 + 覆盖率门禁
- #35 首页仪表盘：`UChart`（`@tanstack/charts`）折线图、删「今日工作」计时器、`behavior_*` 改中性按天宽表、空数据空态口径
- #37 基座分支策略与上游基线记录；#38 空骨架；#47 Node 26 基线；#48 分支与 ruleset；#50 RBAC `/users/me`；#51 菜单模型 API；#54 种子数据与启动幂等同步
