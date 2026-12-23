# XAdmin

后台管理应用。后端 FastAPI + SQLModel，前端 Nuxt 4 + Nuxt UI。本词汇表定义访问控制、导航、身份与基座领域的语言。

## Language

### 访问控制

**Permission**:
授权的最小单位，由一个稳定的三段式权限码标识，格式为 `<domain>:<resource>:<action>`（如 `system:user:read`）。权限是角色可以获得的唯一能力单位。
_Avoid_: 规则（Rule）、菜单权限、节点、scope、ApiPermission、ApiPermissions

**Permission Code**:
Permission 的稳定字符串标识，是代码中的鉴权声明、数据库中的授权记录和前端按钮判断共同引用的值。权限码不随 URL 或菜单改名而变化。
_Avoid_: scope、permission name、rule name、接口权限

**System Permission**:
由后端代码声明、保护某个 API 端点的权限。其权限码和归属由代码决定，管理员只能在后台编辑展示属性，不能创建、改名或删除。
_Avoid_: 内置权限、API 权限

**UI-only Permission**:
不保护任何 API 端点、只用于控制菜单可见性或前端按钮的权限。由管理员在后台创建和维护，属于配置数据而非代码契约。
_Avoid_: 前端权限、菜单权限、虚拟权限

**Permission Catalog**:
全部 Permission 的集合。系统权限由代码注册表同步而来，UI-only 权限由后台维护，两者在目录中共存并标记来源。
_Avoid_: 权限列表、权限清单

**Role**:
用户与 Permission 的中间层。角色通过 Grant 获得权限，用户通过加入角色获得权限；角色本身不直接引用菜单。
_Avoid_: 用户组、岗位

**Grant**:
Role 获得某个 Permission 的关系记录。授权只发生在角色与权限之间，用户不直接持有权限（超级管理员除外）。
_Avoid_: 绑定、关联、分配记录

### 导航与基座

**Menu**:
纯展示的导航节点，可构成树。Menu 不承载授权语义；其可见性是拥有 `visibility_permission` 的函数。
_Avoid_: 规则（Rule）、路由权限、节点

**Menu Item Type**:
Menu 的呈现方式之一：`tab`（渲染前端页面组件）、`iframe`（内嵌页面）、`link`（站外链接）。后两者没有对应的后端接口。
_Avoid_: 菜单类型、跳转类型

**Menu Visibility Permission**:
Menu 上的可空引用，指向一个 Permission。有值时要求访问者持有该权限才可见；为空时对全部已登录用户可见。iframe 与 link 菜单通常依赖 UI-only Permission。
_Avoid_: 菜单权限、可见角色

**逻辑组件名**（Logical Component Name）:
Menu 的 `component` 字段值，标识 `tab` 菜单要渲染的前端页面组件；约定等于菜单 `code`（省略时由服务端自动填入）。后端只保存字符串，前端通过静态注册表解析为页面组件。
_Avoid_: 页面路径、组件路径、前端路径

### 身份

**User**:
以 email 唯一标识的账号主体。用户通过加入 Role 获得 Permission。
_Avoid_: 账号名、username

**Superuser**:
绕过全部 Permission 校验的内置标记，由 `User.is_superuser` 表示。绕过行为只允许发生在唯一的鉴权入口中。
_Avoid_: 管理员、root、超管角色

**Authenticated Request**:
仅要求有效令牌、不要求任何 Permission 的请求。自助接口（本人资料、本人菜单、本人首页数据、本人日志）属于此类。
_Avoid_: 匿名接口、公开接口

### 审计

**Operation Log**:
由审计中间件为已认证用户的写操作自动记下的记录，包含 `user_email` 快照、动作标题、请求方法/路径/参数与响应状态码。`user_email` 是快照而非外键，用户被删或改名后仍可追溯。
_Avoid_: 日志、审计日志、操作记录

**Audit Action**:
写入 Operation Log 的 `title`：由路由上的 `@audit(...)` 显式声明，未声明时取匹配到的 System Permission 的标题，用于在操作日志列表中标识操作类型（如「登录」「新增用户」）。首页行为统计按 `request_path` 识别登录、按审计记录总数计操作，不读取 `title`。
_Avoid_: 操作名、日志标题

### 基座

**上游基线**（Upstream Baseline）:
复制为新基座时 pin 的上游 `full-stack-fastapi-template` commit，记录在 `UPSTREAM.md`。之后有意分叉，不长期跟踪上游。
_Avoid_: 上游版本、模板版本

## Relationships

- 一个 User 加入多个 Role；一个 Role 持有多个 Grant。
- 一个 Grant 指向一个 Permission；Permission 不直接指向 User。
- 一个 User 以 email 唯一标识。
- 一个 Menu 至多引用一个 Permission 作为可见性门槛。
- 一个 `tab` Menu 的逻辑组件名缺省等于其 `code`，由前端静态注册表解析为页面组件。
- System Permission 由代码注册表同步；UI-only Permission 由后台创建。两者都存在 Permission Catalog 中。
