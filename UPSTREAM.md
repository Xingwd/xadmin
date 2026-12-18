# Upstream Baseline

| 项 | 值 |
| --- | --- |
| 上游仓库 | https://github.com/fastapi/full-stack-fastapi-template |
| Pin commit | `a79cf1cd4c4b3884b24a9361844726736ae423fb` |
| Pin tree | `c31cf1f0d15ee39bf84b6fd7726232facfdf8200` |
| Pin 日期 | 2026-12-16 |
| 说明 | 上游 master tip，位于 tag `0.12.0`（`84c5a9e`）之后 86 个提交；上游尚未发布 `0.13.0` |

本仓库 `rebuild/template-nuxt` 分支的第一个提交（`8273ff5`，message 为
`chore: 导入上游 full-stack-fastapi-template 基线（a79cf1c）`）的 tree **逐字节等于**上表
Pin tree，parent 为 `master` tip `b624f8b`（= tag `0.3.0`）。基线提交不混入任何 xadmin
独有文件，因此从第一刻起 `git diff` 就是「有意分叉」的全集。

## 如何复现与上游的差异

```bash
# GitHub 不允许按裸 SHA fetch，必须按分支名取；HTTPS 到 github 不通时可用 SSH URL。
git fetch git@github.com:fastapi/full-stack-fastapi-template.git master
git rev-parse FETCH_HEAD          # 必须是 a79cf1cd4c4b3884b24a9361844726736ae423fb
git diff FETCH_HEAD..HEAD         # = 本项目的全部「有意分叉」
```

只比对基线那一刻：`git diff FETCH_HEAD 8273ff5` 应为空。

## 已删除项

基线提交本身尚无删除。以下为本次「删除上游演示内容并搭起 Nuxt 空骨架」的删除清单。

### 上游演示内容

| 路径 | 原因 |
| --- | --- |
| `packages/`（`react-email` 整套） | 上游的 React 邮件模板工程。新基座保留 `backend/app/email-templates/` 的 HTML 产物，不需要 React Email 构建链。 |
| `release-notes.md` | 上游自身的发布日志，与本项目无关。 |
| `scripts/prepare_release.py`、`scripts/add_latest_release_date.py` | 只为 `release-notes.md` 与上游发布流程服务。 |
| `backend/app/api/routes/items.py` | 上游演示 CRUD，不在 xadmin 能力范围内。 |
| `backend/tests/api/routes/test_items.py`、`backend/tests/utils/item.py` | 同上。 |
| `backend/app/models.py` 中的 `Item` / `ItemCreate` / `ItemUpdate` / `ItemPublic` / `ItemsPublic` 与 `User.items` 关系 | 同上（文件保留，仅删除 Item 相关定义）。 |
| `backend/app/crud.py::create_item` | 同上。 |
| 前端 `frontend/`（React + Vite + shadcn/ui 整套） | 前端整体替换为 Nuxt 4 + Nuxt UI 空骨架，见下方「已改动项」。 |

### 上游自维护 workflow

地图已定「上游 16 个自维护 workflow 一律不搬」，故整目录删除，由本项目自己的单文件 `ci.yml` 取代（已由 [任务：摘除客户端生成钩子并立起覆盖率门禁](https://github.com/Xingwd/xadmin/issues/36) 从零新建）。

`.github/workflows/` 全量 16 个：`add-to-project.yml`、`bump-pre-commit-hooks.yml`、`coverage-status.yml`、`create-draft-release.yml`、`deploy-docker-compose.yml`、`deploy.yml`、`detect-conflicts.yml`、`guard-dependencies.yml`、`issue-manager.yml`、`playwright.yml`、`pre-commit.yml`、`prepare-release.yml`、`test-backend.yml`、`test-docker-compose.yml`、`zizmor.yml`、`actions.lock`。

以及驱动这些 workflow 的 `.github/` 根配置：`artifact-viewer.yml`、`latest-changes.yml`、`pr-push.yml`、`pr-submit.yml`。`dependabot.yml` 也一并删除——它按上游的 4 个生态配置，且引用了已不存在的 `packages/*`，需要重写而非照搬。

## 已改动项

基线提交本身无改动。此后对本就不属于上游的文件（`AGENTS.md`、`CODING_STANDARDS.md`、`GLOSSARY.md`、`UPSTREAM.md`、`docs/`）的维护不算上游改动；对上游已有文件的修改逐条登记于此：

| 路径 | 改了什么 | 为什么 |
| --- | --- | --- |
| `frontend/` | 整目录替换为 Nuxt 4.7.1 + Nuxt UI 4.13.2 空骨架（`ssr: false`、`@nuxtjs/i18n` 10.8.0 整包双语、`@pinia/nuxt` + `@pinia/colada-nuxt`、TypeScript 6、Tailwind 4.3.5、Zod 4.6.7）。无业务页面。 | 前端改用 Nuxt，见 spec #49。 |
| `backend/Dockerfile` | 前端构建阶段由 `bun run build`（Vite → `backend/app/frontend`）改为 `bun run generate`（Nuxt → `.output/public`），并 COPY `.output/public` 到 `backend/app/frontend`；删除 `VITE_API_URL` 构建参数。 | Nuxt 静态产物由后端同源托管。 |
| `compose.override.yml` | 删除 `playwright` 服务（其镜像依赖已被替换的 React `frontend/tests`）；`develop.watch` 的忽略项由 `dist`/`blob-report` 改为 `.nuxt`/`.output`。 | 旧 Playwright 选择器锁死在 Element/React 结构上，随前端重写一起重做（见 spec 的 e2e 决策）。 |
| `backend/app/api/main.py` | 不再注册 `items` 路由。 | Item 已删。 |
| `backend/app/api/routes/users.py` | 删除用户时不再级联删除其 Item。 | Item 已删。 |
| `backend/app/models.py` | 删除 Item 模型族与 `User.items` 关系；`Relationship` 导入随之移除。 | Item 已删。 |
| `backend/app/crud.py` | 删除 `create_item`。 | Item 已删。 |
| `backend/tests/conftest.py` | 收尾清库不再删 Item。 | Item 已删。 |
| `backend/app/alembic/versions/0e5c9f31a2b7_drop_item_table.py` | 新增迁移，接在 `fe56fa70289e` 之后删除 `item` 表。 | 保留上游五步迁移链完整性（地图已定「以 B 的五步链为新起点」），用一次 drop 迁移收尾；`downgrade` 显式 `NotImplementedError`。 |
| `.pre-commit-config.yaml` | 摘除 `generate-frontend-sdk` 与 `add-release-date` 钩子；`biome check`（`npm run lint`）换成 `eslint check`（`bun run lint`）；去掉已不存在的 `frontend/src/client` 排除项。 | 旧钩子指向已删除的生成链路与发布脚本；前端 lint 工具由 Biome 换成 ESLint（Nuxt 生态默认）。客户端生成钩子的正式摘除见 #36。 |
| `package.json`（根） | workspace 只剩 `frontend`；脚本去掉 `email:*` 与 `test`/`test:ui`（待 e2e 重写后恢复），补 `build`/`generate`。 | `packages/*` 与旧 Playwright 已删。 |
| `.env` | 改为上游字段形状（`DATABASE_URL` 等），`PROJECT_NAME=XAdmin`，`FIRST_SUPERUSER` 改为邮箱，去掉 `BACKEND_CORS_ORIGINS`、`STACK_NAME`、`POSTGRES_SERVER` 等 xadmin 旧字段。 | 身份模型以 email 为准，CORS 由 `FRONTEND_HOST` 唯一决定（地图已定）。 |
| `.gitignore` / `.dockerignore` | 由 `frontend/dist` 等改到 Nuxt 的 `.nuxt`/`.output`/`.data`。 | 构建产物目录变了。 |
| `.gitignore` | `node_modules/` 改为 `node_modules`（无尾斜杠），使 `scripts/setup-worktree.sh` 创建的 `node_modules` 符号链接也被忽略。 | worktree 符号链接此前显示为未跟踪文件。 |
| `pyproject.toml` | `[tool.typos.files]` 的 `frontend/` 排除项改为 `.nuxt`/`.output`/`public`。 | 目录结构变了。 |
| `backend/pyproject.toml` | 新增 `[tool.pytest.ini_options] addopts = "--import-mode=importlib"`。 | 不同测试目录含同名模块（`core/test_security.py` 与 `models/test_security.py`）时避免 `import file mismatch`。 |
| `scripts/setup-worktree.sh` | 新建 worktree 时 `mkdir -p backend/app/frontend`。 | `app.main` 导入时要求该静态目录存在（被 `.gitignore` 忽略，新 worktree 没有构建产物）。 |
| `backend/pyproject.toml` | 新增 `[tool.coverage.report] fail_under`（按实测覆盖率向下取整，数值与测量记录见该文件注释）。 | 后端覆盖率门禁，见 #36。 |
| `backend/scripts/lint.sh` | `mypy` / `ty` / `ruff check` / `ruff format --check` 的检查范围由 `app` 扩到 `app tests`。 | 测试文件此前只在 pre-commit 里被 ruff 检查，本机 prek 不可用、`--no-verify` 提交时完全漏检；见 `/retro` 复盘。 |
| `.pre-commit-config.yaml` | `local-mypy` / `local-ty` 钩子的检查范围由 `backend/app` 扩到 `backend/app backend/tests`。 | 与 `backend/scripts/lint.sh` 范围保持一致。 |
| `frontend/` | 前端外壳：登录页、布局、侧边栏菜单、标签栏与全屏、catch-all 动态路由、`usePermission()`、Pinia user/tabs store、`/users/me` bootstrap、生成的 API 客户端（`frontend/app/client`，进 git）、lucide 图标本地打包。 | T3（#53）。 |
| `scripts/generate-client.sh` | 重生成客户端后删除临时 `frontend/openapi.json`（该文件已进 `.gitignore`），步骤改为 `bun run --filter frontend generate-client`。 | T3（#53）；客户端生成落点。 |
| `backend/app/main.py` | `app.frontend(...)` 显式 `fallback="index.html"`。 | Nuxt 静态产物带 `404.html`，FastAPI 默认 `auto` 回退会让深链返回 404 状态码。 |
| `.github/workflows/ci.yml` | 新增 `client-drift` job：重生成客户端后 `git diff --exit-code -- frontend/app/client`。 | 见 #31 研究结论与 #36；客户端漂移检查。 |

## 与上游的关系

一次性现代化后**有意分叉**，不长期跟踪上游。不配置 `upstream` remote。
本文件是这条决定的唯一登记处；决策背景见 issue #37。
