# Repository Guidelines

## Project Structure & Module Organization

XAdmin is a full-stack admin app. Backend code lives in `backend/app`: FastAPI routes in `api/routes`, SQLModel models in `models`, CRUD helpers in `crud`, configuration in `core`, and Alembic migrations in `alembic`. Backend tests mirror these areas under `backend/tests`.

Frontend code lives in `frontend/app`: pages in `pages`, UI in `components`, stores in `stores`, styles in `assets/css`, and generated API client files in `client`. Translations live in `frontend/i18n/locales` (one file per language). Static screenshots are in `img`; Compose files and root scripts support local and CI workflows. Frontend module layout, gold-standard page anatomy, and e2e/selector conventions: `frontend/README.md`.

Authorization: system permission codes are declared in `backend/app/core/permissions.py`; permission resolution and the superuser bypass live in `backend/app/core/authorization.py`; frontend gating reads the permission set from `/users/me`. Domain terms and decisions are in `GLOSSARY.md` and `docs/adr/`.

旧版实现（Vue 3 + Element Plus + 旧后端）位于 `master`（tag `0.3.0`，`b624f8b`）；重建期的票需要对照旧行为时读取该树（如 `git show master:backend/app/core/permissions.py`），不要以 `develop` 为参照——它只是本地遗留分支。参考实现：`git show master:backend/app/api/routes/users.py`、`git show master:backend/app/core/db.py`。

重建期的 spec 是 issue #49。票正文若与更晚的已关闭决议票冲突，以决议票为准；开工前先读 spec #49 的「已定事项」节（`gh issue view 49`），并检查目标票的依赖与评论。已关闭决议票速查见 `docs/decisions/README.md`。

## Build, Test, and Development Commands

### Frontend

- `bun run dev`: start the Nuxt dev server.
- `bun run build`: build for production.
- `bun run generate`: build the static SPA (`ssr: false`); the deployable artifact is `.output/public`.
- `bun run preview`: preview the production build.
- `bun run lint`, `bun run typecheck`: run ESLint and Nuxt type checks.
- `bun run --filter frontend check:i18n`: locale key/structure checks; rule list lives at the top of `frontend/scripts/check-i18n.ts`.
- `bun run --filter frontend check:colors`: design-token checks (no hardcoded colors / raw Tailwind palette classes / legacy `--xa-*`/`--el-*` vars); rule list lives at the top of `frontend/scripts/check-colors.ts`.

### Backend

- `cd backend && fastapi dev app/main.py`: start the backend dev server.
- `cd backend && uv run bash scripts/test.sh`: run pytest with coverage report.
- `cd backend && uv run bash scripts/lint.sh`: run mypy, `ty`, Ruff lint, and Ruff format check.
- `cd backend && uv run alembic upgrade head`: apply database migrations.
- `cd backend && uv run alembic downgrade -1`: rollback one migration.
- `cd backend && uv run alembic revision --autogenerate -m "description"`: generate a new migration.

### Local Dev (without Docker for app servers)

- `docker compose up -d db`: start the database service.
- `bun run dev:backend`: start FastAPI with auto-reload (logs in `.dev-logs/backend.log`).
- `bun run dev:frontend`: start Nuxt (logs in `.dev-logs/frontend.log`).

### Full Stack (Docker Compose)

- `docker compose watch`: start the full local stack in watch mode (preferred for development).
- `docker compose up -d`: start the full local stack in detached mode.
- `docker compose logs <service>`: view logs for a specific service (e.g., `backend`, `db`).
- `bash scripts/test.sh`: build containers, run backend tests, then tear down.
- `bash scripts/generate-client.sh`: regenerate the frontend API client after backend API changes.

### Pre-commit Hooks

The project uses `prek` (a modern pre-commit alternative). Install it once:

- `cd backend && uv run prek install -f`

Run manually on all files:

- `cd backend && uv run prek run --all-files`

## Environment Prerequisites

- **Node.js 26** (exact pin `26.12.1` in `.node-version` and `.nvmrc`; `engines.node: ">=26"` in `package.json`). `fnm use` / `nvm use` picks the pin up from either file. Nuxt 4.7.1's own `engines.node` is `^22.22.3 || ^24.15.0 || >=26.0.0`, and `@nuxt/cli` only *warns* when the running version falls outside it — it never aborts — so the baseline is a policy we hold ourselves to, not a hard stop.
- [bun](https://bun.sh) for frontend package management and scripts. **Use bun ≥ 1.4** (self-reported Node compatibility 26.x, i.e. it satisfies the baseline on its own). On bun 1.3.x the shell reports `process.versions.node` = 24.3.0, below the pin, and `nuxt` prints the "unsupported" warning on every build; `bun install` and `bun run` themselves work either way.
- [uv](https://docs.astral.sh/uv) for Python environment and dependency management.
- Docker and Docker Compose for local stack development.
- PostgreSQL (via Docker Compose) for the database.

Node is only needed for the toolchain and the `nuxt` CLI, never for the app runtime: Nuxt builds with `ssr: false` + `nuxt generate`, so the deployable artifact is static files that the backend serves.

## Quick Start

For new contributors: install dependencies (`cd frontend && bun install`, `cd ../backend && uv sync`), edit `.env` directly (the backend reads it via `env_file="../.env"`), then run `docker compose watch` and, on the first run only, `cd backend && uv run alembic upgrade head`.

In a fresh git worktree, run `bash scripts/setup-worktree.sh` first: it ensures `.env` files exist, links or installs `node_modules`, and runs `uv sync`.

## Local Development URLs

When running locally:

- Frontend (Nuxt dev server): http://localhost:3000
- Backend API: http://localhost:8000
- API docs (Swagger UI): http://localhost:8000/docs
- Traefik UI (Docker Compose): http://localhost:8090

## Coding Style & Naming Conventions

Python targets 3.14 and uses Ruff plus strict `mypy` and `ty`. Keep backend modules lowercase with snake_case filenames, classes in PascalCase, and functions, variables, and pytest tests in snake_case.

Frontend uses Nuxt 4 (`ssr: false`), Nuxt UI 4, TypeScript, and `@nuxtjs/i18n`. Prefer PascalCase for Vue components, camelCase for TypeScript symbols, and route/view names that match the feature area.

Review-time judgement rules live in `CODING_STANDARDS.md`.

## Testing Guidelines

Backend tests use pytest and coverage. Place tests under `backend/tests/<area>/test_*.py`, matching the module being exercised. Update API route, CRUD, and model tests when backend behavior changes. Locally run `cd backend && uv run pytest tests -q` against the `db` service; teardown restores the seeded baseline. On a fresh database (new worktree or volume), run `cd backend && uv run bash scripts/prestart.sh` first (migrations + seed), otherwise pytest fails on missing tables. The coverage gate is `[tool.coverage.report] fail_under` in `backend/pyproject.toml` (baseline value documented in the file), enforced by `backend/scripts/test.sh` (which runs `coverage report`) and therefore in CI.

Frontend end-to-end tests use Playwright. The suite is being rewritten for Nuxt; keep specs focused on user workflows and add one per module as that module lands. The users module (`frontend/tests/users.spec.ts`) is the first; the scaffold (config, `tests/helpers/{api,shell}.ts`, auth setup) and the `e2e` CI job landed with it (see #46). Run `bun run test` from the repo root; `bunx playwright test` must be run from `frontend/` (the config lives at `frontend/playwright.config.ts`), otherwise every case fails with `Cannot navigate to invalid URL`. Selector conventions are documented in `frontend/README.md`.

The frontend shell (login, layout, permission bootstrap, menu routing, tabs) is in place. Button gating goes through `usePermission().can(code)` only; menus come filtered from `/users/me`. Menu icons are lucide (`i-lucide-*`) and are bundled locally by `@iconify-json/lucide` (no runtime Iconify API).

## Commit & Pull Request Guidelines

Git history uses concise Conventional Commit-style prefixes such as `fix:`, `chore:`, and `refactor:`; Chinese descriptions are common and acceptable. Keep commits scoped to one change.

Pull requests should include a short summary, test results, issue links when available, and screenshots or recordings for visible UI changes. Note migrations, `.env` changes, or regenerated client code. `Closes #N` in a PR body only auto-closes when the PR merges into the default branch: for PRs merged into `rebuild/template-nuxt`, run `gh issue close <number> --comment "..."` after the merge (see `docs/agents/issue-tracker.md`).

## Gotchas

- The backend lint script runs both `mypy` and `ty` (a newer Python type checker). Both must pass.
- You can mix local and Docker Compose development: both the local dev servers and Docker Compose use the same ports (frontend 3000, backend 8000). Stop a Docker service and start its local equivalent without changing URLs.
- Pre-commit hooks use `prek` (not the traditional `pre-commit` package). After installing with `uv run prek install -f`, hooks run automatically on `git commit`.
- The `generate-client` pre-commit hook has been removed: the API client (`frontend/app/client`, committed to git) is regenerated manually with `bash scripts/generate-client.sh` after backend API changes, and CI's `client-drift` job fails if it is out of date. Never hand-edit `frontend/app/client`.
- Git worktrees do not check out ignored `node_modules`; run `scripts/setup-worktree.sh` so Nuxt and the pre-commit hooks can find dependencies. It only links the main checkout's `node_modules` when `package.json`/`bun.lock` are identical; otherwise it runs `bun install --frozen-lockfile` inside the worktree.
- Each git worktree is its own Docker Compose project (named after the directory). A worktree's `db` container binds host port 5432, so only one worktree can run it at a time; when finishing in a worktree, run `docker compose down` from inside it (keeps the `app-db-data` volume; use `docker compose down -v` only after the user confirms deleting the volume), otherwise its container, network and volume linger. If another worktree's `db` is holding 5432, your `.env` still points at `localhost:5432`: running backend tests or e2e then hits that other worktree's database, and pytest teardown's `reset_db` wipes its seed (symptom: sporadic 401 / missing seeded menu in the other session). Do not run backend tests or e2e from two worktrees at the same time.
- In the rebuild branch, name feature branches `rebuild/t<N>-<slug>` (or `chore/retro-t<N>`, `chore/retro-...`) and open PRs against `rebuild/template-nuxt`.
- `backend/app/frontend/` is generated (gitignored): Playwright / `generate` copies the static SPA there. Searching `backend/app` with plain `grep` also scans that bundle and can blow up output — use `rg` (respects `.gitignore`) or add `--include='*.py'`.
- Nuxt 4 puts app code under `frontend/app` and translations under `frontend/i18n`; `frontend/tsconfig.json` extends the generated `.nuxt/tsconfig.json`, which `postinstall` (`nuxt prepare`) produces, so run `bun install` before `bun run typecheck` in a fresh worktree.
- `local-frontend-typecheck` pre-commit hook runs `bun run --filter frontend typecheck` on frontend changes; if `prek` is not installed locally, run it manually before committing.
- `local-i18n-check` pre-commit hook (and the CI `frontend` job) runs `bun run --filter frontend check:i18n`; rule list is at the top of `frontend/scripts/check-i18n.ts` (dynamic keys like `` t(`modules.${view}`) `` count by prefix).
- `local-color-token-check` pre-commit hook (and the CI `frontend` job) runs `bun run --filter frontend check:colors`; rule list is at the top of `frontend/scripts/check-colors.ts`. Colors come from Nuxt UI semantic tokens (`bg-default` / `text-highlighted` / `border-default` / `text-primary` …), with `primary: 'blue'` / `neutral: 'slate'` mapped in `frontend/app/app.config.ts` (#42). Dark mode is `@nuxtjs/color-mode` three-state (`system` / `light` / `dark`) stored in `localStorage` key `nuxt-color-mode`; `frontend/app/assets/css/main.css` sets `color-scheme` on `html` so the pre-hydration paint is already dark and does not flash white.

## Security & Configuration Tips

Local configuration is read from `.env`. Replace default secrets such as `SECRET_KEY`, `FIRST_SUPERUSER_PASSWORD`, and `POSTGRES_PASSWORD`, and do not commit real credentials.

## Agent skills

### Issue tracker

Issues and specs live as GitHub issues in `Xingwd/xadmin`, via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Five canonical roles with default label strings (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.
