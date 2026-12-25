# 换基座重建：以 full-stack-fastapi-template 为基座、Nuxt 前端与两阶段重构

## Context

旧 xadmin 是 Vue 3 + Element Plus 的管理后台，前端核心依赖一套自建的声明式表格/表单框架（`xaTable.ts`）；权限侧 ADR-0001 声称按钮门控由 `v-permission` 承担，但该指令从未在任何 `.vue` 文件中使用，实际门控只在 `xaTable.auth()` 的两处调用点。上一轮「以 full-stack-fastapi-template 为基座、Nuxt + Nuxt UI 重建」的尝试效果不达预期：前端观感与交互距离成熟管理后台差距大、工程流程偏重、重建方向与实际期望不符。

上游 `fastapi/full-stack-fastapi-template` 已提供 xadmin 缺少的一整套基础设施：Sentry、邮件子系统（Jinja 模板）、公开注册、忘记/重置密码、开户邮件、同源托管、Compose/Mailpit/CI 骨架。本次决定彻底重构，不复刻、不迁移旧 xadmin 的任何功能与数据，并把目标拆成两阶段：先与模板能力对等，再对标 buildadmin 的核心功能与视觉。

## Decision

- **基座与分支**：整树复制本地 `full-stack-fastapi-template` 的 pin `7578e89`（2026-12-21）作为长期分支 `rebuild/fastapi-nuxt` 的首提交，首提交 tree 与上游逐字节一致；不配置 `upstream` remote，基线记录在根目录 `UPSTREAM.md`，之后有意分叉。`master` 是单 trunk，阶段一与阶段二全部验收后以 merge commit 合并。
- **两阶段重构**：阶段一（`rebuild/fastapi-nuxt`）保留模板后端能力与契约，前端用 Nuxt + Nuxt UI 重写并对齐模板前端全部页面与流程；阶段二在阶段一基座上实现 buildadmin 的核心功能与视觉效果（canonical RBAC、菜单、操作日志、仪表盘、系统配置、附件、多布局与标签页、双语等）。
- **破坏式切换**：不迁移旧 xadmin 的用户、角色、授权、操作日志等任何数据，不保留旧 Vue 3 + Element Plus 前端，也不兼容旧 Playwright 选择器。
- **删除模板 React 前端与 react-email**：模板前端 React/Vite 代码整体替换为 Nuxt 前端，删除 `packages/react-email` 与根 `email:*` 脚本；邮件模板改为直接维护 `backend/app/email-templates/*.html` 的 Jinja 文件。
- **前端技术栈与开发原则**：Nuxt 4 + Nuxt UI 4，`ssr: false` 静态 SPA 由 FastAPI 同源托管；Vue 3、Pinia、`@nuxtjs/i18n`、Tailwind CSS 4、Zod；API 客户端由 hey-api 从 OpenAPI 手动生成（不设 git commit 自动生成钩子）。优先使用框架/组件库原生能力（`useFetch`/`useAsyncData`/`$fetch`、路由中间件、`UForm` + Zod、Nuxt UI 组件），不自建表格/表单框架、字段渲染器注册表或弹窗控制器。阶段二的菜单 `component` 约定为逻辑组件名（缺省等于菜单 `code`），前端以静态组件映射表（字面量 `() => import()`）解析为页面组件，缺键落 404。
- **后端契约在阶段一保持模板原样**：`User`（email 登录）、`Item`、公开注册、忘记/重置密码、邮件发送（Jinja 模板 + Mailpit）、Admin 用户管理、用户设置、`/private`、`/utils`；列表保持 `{data, count}` 与 `skip`/`limit` 分页；主键沿用模板 UUID。阶段二再扩展 RBAC 字段、`username` 等用户属性与列表查询参数。
- **身份模型**：阶段一沿用模板以 email 登录；阶段二在保留 email 的基础上新增 `username`（唯一）等字段，并沿用 ADR-0001 的 canonical RBAC 设计（`User — Role — Permission`、独立 `Menu`、`core/authorization.py` 唯一鉴权入口）。
- **核心依赖升级**：后端与前端核心框架均取实现时最新稳定版（核验日期与版本见 `AGENTS.md`）；TypeScript 因 `vue-tsc` 尚不兼容 TS 7 而固定 6.0.3。
- **测试与 CI**：后端保留模板 pytest 套件并适配；前端 Playwright e2e 改写为 Nuxt 选择器并覆盖模板全部流程；CI 合并为单文件 `.github/workflows/ci.yml`，触发 `master` 与 `rebuild/**`，包含后端 lint/pytest/覆盖率门禁、前端 lint/typecheck/build、Playwright e2e 与空库 Compose 检查。

## Considered Options

- **在旧 xadmin 上原地改造**：保留 Element Plus 与自建 `xaTable` 框架，只补缺失的基础设施。改动小，但旧框架维护成本仍在，也无法吸收上游的邮件/找回密码/同源托管等基础设施，且 ADR-0001 的文档与代码背离无法消除。放弃。
- **继续上一轮重建分支或长期跟踪上游**：上一轮分支 `rebuild/template-nuxt` 的方向与期望不符，工程流程偏重；长期跟踪上游需要配置 `upstream` remote 并持续 rebase，与本项目阶段二对标 buildadmin 的演进方向冲突，冲突成本随进度增长。放弃。
- **只从上游 cherry-pick 特定特性**：上游前端已是 React，后端模型与身份假设与旧 xadmin 不兼容，逐特性移植的收益低于整体替换。放弃。

## Consequences

- 旧 xadmin 的代码、数据模型与测试不迁移；阶段一后端回归网为模板 pytest 套件（覆盖率门禁见 CI 与 `AGENTS.md`），前端回归网为 Playwright e2e。
- **ADR-0001 的勘误**：ADR-0001 保留原文作为历史记录，但其 Consequences 中「`v-auth` 后缀约定被 `v-permission` 精确码匹配取代」的描述与旧代码不符——`v-permission` 从未在任何 `.vue` 中使用；且换基座后旧 RBAC 实现已整体移除。canonical RBAC 的设计结论保留为阶段二目标，阶段二的前端门控唯一入口为 `usePermission()`。
- 阶段一不包含 RBAC 权限树/菜单/操作日志等 buildadmin 能力，这些在阶段二按票实现；阶段二可以在模板模型与契约上扩展。
- 上游基线、复现命令与差异记录在 `UPSTREAM.md`；`GLOSSARY.md` 补入「逻辑组件名」「User」「上游基线」并修正旧前端栈描述。
- 文档（`README.md`、`development.md`、`AGENTS.md`、前后端 README）适配 Nuxt 前端与新的本地/容器流程；依赖版本核验日期记录在 `AGENTS.md`。
