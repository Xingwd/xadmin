# 采用 canonical RBAC，菜单与权限分离

## Context

原模型把菜单、前端路由和 API 权限放进同一张 `rule` 树表：`Rule.name` 同时充当路由名、菜单标识和权限码，权限码由 API 路径拼成（`/api/v1/users/:read`）；角色直接关联 rule 节点；登录时把全部 rule 名写进 JWT 的 `scopes`。这导致改 URL 等于改权限、撤权要等 token 过期、权限只支持 CRUD 四件套、菜单和接口授权无法独立表达。

## Decision

采用 canonical RBAC：`User — Role — Permission` 三张实体加 `role_permission` / `user_role` 关联表。`Menu` 成为独立的、纯展示的导航实体，可见性由菜单上可空的 `visibility_permission` 推导。权限码改为稳定的三段式 `<domain>:<resource>:<action>`。JWT 只承载身份（`sub` + `exp`），权限每次请求从数据库解析，由 `require_permission` / `require_any_permission` 依赖校验，鉴权与 superuser bypass 集中在 `core/authorization.py`。系统权限由代码注册表定义并同步到数据库，UI-only 权限允许管理员在后台维护。本次切换为破坏式重置，不迁移旧用户、角色、授权和操作日志。

## Considered Options

- **Casbin**：策略 DSL 灵活，但当前场景不需要 ABAC 或多域，额外依赖与 UI 适配成本大于收益。
- **保留统一 rule 树只修设计债**：改动小，但"一个字符串承担四种身份"的结构性耦合仍在，权限与菜单无法独立演进。
- **外部授权服务（OpenFGA / SpiceDB / Keycloak）**：适合多服务强一致场景，对单体后台属于过度设计。

## Consequences

- 权限变更立即生效，无需重新登录；token 不再随权限数量膨胀。
- 菜单可见性与接口授权解耦；iframe / 站外链接菜单通过 UI-only 权限控制可见性。
- 前端 `v-auth` 的 `index/add/edit/del` 后缀约定被 `v-permission` 精确码匹配取代；动态路由只注册服务端返回的菜单。[^erratum]
- 旧 `rule`、`rolerulelink`、`ApiPermissions`、`oauth2_scopes` 及相关 CRUD/路由全部删除；初始 Alembic 迁移 squash 为最终模型，部署时必须删库重建。
- 新增 `system:permission:*` 权限用于维护 UI-only 权限；系统权限只能由代码注册表同步。

[^erratum]: 勘误：见 ADR-0002——`v-permission` 从未被使用，此描述与旧代码不符；且换基座后旧 RBAC 实现已整体移除。canonical RBAC 的其余结论保留为阶段二目标，新前端门控唯一入口为阶段二引入的 `usePermission()`。
