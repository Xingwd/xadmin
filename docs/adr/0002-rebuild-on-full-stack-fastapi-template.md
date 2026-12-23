# 以 full-stack-fastapi-template 为基座重建 xadmin

## Context

现有 xadmin 是一个 Vue 3 + Element Plus 的管理后台，前端核心依赖一套 609 行的声明式表格/表单框架（`utils/xaTable.ts` + `components/table` 三层）；权限侧 ADR-0001 声称按钮门控由 `v-permission` 指令承担，但该指令注册后从未在任何 `.vue` 文件中使用——真正生效的门控只有 `xaTable.auth()` 两处调用点。

技术栈也已过期：Vue 3 + Vite + Element Plus 的组合上，Node 20 已 EOL，而前端生态（Nuxt UI 的表格/表单/i18n/暗色能力）已能直接覆盖原先自建框架的职责。同时，上游 `fastapi/full-stack-fastapi-template` 提供了 xadmin 缺少的一整套基础设施（Sentry、邮件子系统、找回密码/重置密码、开户邮件、同源托管、Modern 部署链路）。在 ADR-0001 之后，xadmin 的后端已演化成独立体系，与上游的 React 前端已完全分叉，无法通过 cherry-pick 吸收上游改动。

## Decision

复制 `fastapi/full-stack-fastapi-template`（pin `a79cf1c`）为新基座，前端改用 Nuxt 4 + Nuxt UI 重写，并在其上重新实现 xadmin 的全部能力（canonical RBAC、system 模块（用户 / 角色 / 权限 / 菜单 / 操作日志）、登录、个人中心、首页）。

> 注：spec #49 正文多处写「六个 system 模块」，但其后列举的名字与旧版 `frontend/src/views/system/` 都只有五个（用户 / 角色 / 权限 / 菜单 / 操作日志）；本 ADR 与实现按实际的五个表述。

决定包括：

- **基座与分支**：首个提交的 tree 逐字节等于上游 pin `a79cf1c`；不配置 `upstream` remote；在长期分支 `rebuild/template-nuxt` 上推进，`master` 是单 trunk，验收标准全部满足后以 merge commit 合并。
- **破坏式切换**：无生产数据，不迁移旧用户、角色、授权和操作日志，不写任何数据迁移脚本。旧版 `tests/crud/` 的独立测试不移植，行为改由 HTTP API 主缝覆盖。
- **一次性现代化**：之后有意分叉，不长期跟踪上游；上游基线记录在根目录 `UPSTREAM.md`，含复现 diff 的命令。
- **身份模型**：email 为唯一身份（`EmailStr` + 唯一约束），`username` 字段完全删除；操作日志的用户快照列改为 `user_email`。
- **主键与模型布局**：库内统一 UUID；所有表必须有显式 `__tablename__`；`models/` 拆包，不用上游的单文件 `models.py`。
- **列表契约**：列表响应统一 `{data, count}`，分页统一 offset 语义，废弃页数式 `skip`。
- **查询层**：放弃旧版 `Operator` 枚举 / `build_where_clause` / `handle_search_params` / 列白名单，commonSearch 高级搜索面板随之取消，只保留简单查询框。
- **前端权限门控**：唯一入口是 `usePermission()` composable，读 Pinia user store 中的 `permissions`；未授权一律隐藏而非禁用；菜单不参与前端门控（后端过滤是唯一计算点）；权限变更不主动刷前端 store，靠 401/403 统一处理兜底，强制点在后端；superuser 通配 `"*"` 在前端就地判断。
- **不造表格/表单框架**：不封装 xtable 式框架，不做渲染器注册表、动态字段分发器、弹窗控制器；各模块允许重复列定义、表单 schema、工具栏按钮，只在逐字重复第二次且形态稳定时抽薄 composable。
- **菜单 component 契约**：`Menu.component` 保留，存逻辑组件名，约定等于菜单 `code`（`tab` 菜单省略时服务端自动填 `code`）；前端手写静态注册表 `frontend/app/utils/menu-components.ts`，字面量 `() => import()`，缺键渲染页面级 404；后端不维护组件清单。图标统一 lucide `i-lucide-*` 并本地打包 `@iconify-json/lucide`。

## Considered Options

- **在 A 上原地改造**：保留 Element Plus 与现有 `xaTable` 框架，只补缺失的基础设施。改动小，但 Node 20 已 EOL、自建表格框架的维护成本（609 行 + 三层组件 + 7 个未使用渲染器 + 3 个 latent bug）仍在，也无法消除 ADR-0001 的文档与代码背离。放弃。
- **长期跟踪上游**：配置 `upstream` remote 并定期 rebase。与本项目「有意分叉」的演进方向冲突——身份模型、主键、数据模型都会偏离上游，冲突成本随进度指数增长。放弃。
- **只挑特定特性**：从上游 cherry-pick 邮件/找回密码等模块，保留旧基座其余部分。上游前端已是 React，后端模型/身份假设与本项目不兼容，cherry-pick 的收益低于整体替换。放弃。

## Consequences

- 旧版 168 个测试按模块移植改写，先红后绿；后端 pytest 持续全绿是迁移期唯一的真实回归网（旧 Playwright 选择器全部锁死在 Element 结构上，切换即失效）。
- **ADR-0001 的勘误**：ADR-0001 保留原文作为历史记录，但其 Consequences 中「`v-auth` 后缀约定被 `v-permission` 精确码匹配取代」的描述与代码不符——`v-permission` 指令从未在任何 `.vue` 中使用，实际门控在 `xaTable.auth()` 的两处调用点。已在该行加脚注指向本 ADR。canonical RBAC 的其余结论仍有效并沿用。
- `GLOSSARY.md` 补入新领域词「逻辑组件名」「上游基线」「User」，并修正「前端 Vue 3」与 `tab` 菜单的过时描述。
- 上游基线 commit 与删除/改动清单记录在 `UPSTREAM.md`，本 ADR 不重复登记。
