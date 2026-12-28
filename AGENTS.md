# Repository Guidelines

## Project Structure & Module Organization

XAdmin is a full-stack admin app built on a forked `full-stack-fastapi-template` baseline
(see `UPSTREAM.md`). Backend code lives in `backend/app`: FastAPI routes in `api/routes`,
SQLModel models in the `models/` package (one module per entity, re-exported from
`models/__init__.py`), CRUD helpers in the `crud/` package (one module per entity),
configuration in `core`, and Alembic migrations in `alembic`. Backend tests mirror these areas
under `backend/tests`.

Frontend code lives in `frontend/app`: auth pages and the catch-all menu route under `pages`,
page components under `views` (resolved by logical component name through
`utils/view-registry.ts`), menu/navigation helpers in `utils/menus.ts` and `composables/useMenus.ts`,
the root shell in `app.vue`, generated API client files in `client`, and styles in `assets/css`.
Nuxt configuration is in `frontend/nuxt.config.ts`; local Nuxt modules live in `frontend/modules`
(currently `lucide-icons.ts` for the locally bundled Lucide icon names); i18n messages live in
`frontend/i18n/locales`. Static assets are in `frontend/public`. The built SPA is written to
`backend/app/frontend` and served by FastAPI.

## Build, Test, and Development Commands

### Frontend

- `bun run dev`: start the Nuxt development server on port 3000.
- `bun run build`: build the static SPA into `backend/app/frontend`.
- `bun run preview`: preview the production build.
- `bun run lint`, `bun run typecheck`: run ESLint and Nuxt type checking.
- `bun run test` or `bun run test:ui`: run Playwright headlessly or with the UI.
- `bun run generate-client`: regenerate the frontend API client from the OpenAPI schema.

### Backend

- `cd backend && uv run fastapi dev app/main.py`: start the backend dev server.
- `cd backend && uv run bash scripts/test.sh`: run pytest with coverage report.
- `cd backend && uv run bash scripts/lint.sh`: run mypy, `ty`, Ruff lint, and Ruff format check.
- `cd backend && uv run alembic upgrade head`: apply database migrations.
- `cd backend && uv run alembic downgrade -1`: rollback one migration.
- `cd backend && uv run alembic revision --autogenerate -m "description"`: generate a new migration.

### Local Dev (without Docker for app servers)

- `bun run dev:db`: start PostgreSQL and Mailpit with Docker Compose.
- `bun run dev:backend`: start FastAPI with auto-reload (logs in `.dev-logs/backend.log`).
- `bun run dev:frontend`: start Nuxt (logs in `.dev-logs/frontend.log`).

### Full Stack (Docker Compose)

- `docker compose watch`: start the full local stack in watch mode (preferred for development).
- `docker compose up -d`: start the full local stack in detached mode.
- `docker compose logs <service>`: view logs for a specific service (e.g., `backend`, `db`).
- `bash scripts/test.sh`: build containers, run backend and Playwright tests, then tear down.
- `bash scripts/generate-client.sh`: regenerate `frontend/app/client` after backend API changes.

### Pre-commit Hooks

The project uses `prek` (a modern pre-commit alternative). Install it once:

- `uv run prek install -f`

Run manually on all files:

- `uv run prek run --all-files`

## Environment Prerequisites

- [bun](https://bun.sh) for frontend package management and scripts.
- [uv](https://docs.astral.sh/uv) for Python environment and dependency management.
- Docker and Docker Compose for local stack development.
- PostgreSQL (via Docker Compose) for the database.

## Quick Start

For new contributors:

```bash
# 1. Install dependencies
bun install
cd backend && uv sync

# 2. Configure environment (edit local defaults in .env)

# 3. Start the full stack
docker compose watch

# 4. Apply database migrations (first run only)
cd backend && uv run alembic upgrade head
```

In a fresh git worktree, run `bash scripts/setup-worktree.sh` first: it ensures `.env` files exist,
links or installs `node_modules`, and runs `uv sync --all-packages`.

## Local Development URLs

When running locally:

- Frontend (Nuxt dev): http://localhost:3000
- Backend API: http://localhost:8000
- API docs (Swagger UI): http://localhost:8000/docs
- Mailpit: http://localhost:8025
- Traefik UI (Docker Compose): http://localhost:8090

## Coding Style & Naming Conventions

Python targets 3.14 and uses Ruff plus strict mypy and `ty`. Keep backend modules lowercase with
snake_case filenames, classes in PascalCase, and functions, variables, and pytest tests in
snake_case.

Frontend uses Nuxt 4, Vue 3, Nuxt UI, TypeScript, Pinia, `@nuxtjs/i18n`, Tailwind CSS 4, and
ESLint. Prefer PascalCase for Vue components, camelCase for TypeScript symbols, and route/page
names that match the feature area. Do not hand-edit `frontend/app/client`; regenerate it.
TypeScript is pinned to 6.0.3 because `vue-tsc` is not yet compatible with TypeScript 7.

## Dependency Versions

Core framework versions were verified as the latest stable releases on 2026-12-25; see
[`docs/dependency-versions.md`](./docs/dependency-versions.md) for the full list.

Review-time judgement rules live in `CODING_STANDARDS.md`.

## Testing Guidelines

Backend tests use pytest and coverage. Place tests under `backend/tests/<area>/test_*.py`,
matching the module being exercised. Update API route, CRUD, and model tests when backend behavior
changes. Locally start the database first (`docker compose up -d --wait db`) and run
`cd backend && uv run pytest tests -q` against it (with `FASTAPI_ENV=development` when no frontend
build is present); teardown restores the seeded baseline. The coverage gate (`fail_under = 93.51`,
`precision = 2`) lives in `backend/pyproject.toml`; CI runs plain `uv run coverage report`.

Frontend end-to-end tests use Playwright from `frontend/playwright.config.ts`. Keep specs focused on
user workflows and run `bun run test` before submitting UI changes. Locally the e2e run needs the
backend (`bun run dev:backend`) and Mailpit (`bun run dev:db`); `bun run test` starts the Nuxt dev
server itself, and that dev server **empties `backend/app/frontend`** on start. Before submitting,
also run the suite against the production build the way CI does: `bun run build` (again after any
dev-server run), then `PLAYWRIGHT_BASE_URL=http://localhost:8000 bun run test` against the served
app. `bun run typecheck` also runs `tsc -p frontend/tsconfig.tests.json` over `frontend/tests`, so
Playwright specs are typechecked too. To serve the build locally, run
`cd backend && uv run uvicorn app.main:app --port 8000` (leave `FASTAPI_ENV` as configured in
`.env`; settings only accepts `development` or unset, and `app.frontend()` serves
`backend/app/frontend` either way). Specs that create users import `test`
from `tests/fixtures.ts` and push the email into `createdUsers`, which deletes those rows on
teardown. Mailpit-delivered emails (the new-account email sent when an admin creates a user, and
password recovery) are asserted in `tests/emails.spec.ts` and `tests/reset-password.spec.ts`.
Public signup (`POST /users/signup`) sends no email, matching the upstream template; the test-email
endpoint is covered by backend pytest.

## Commit & Pull Request Guidelines

Git history uses concise Conventional Commit-style prefixes such as `fix:`, `chore:`, and
`refactor:`; Chinese descriptions are common and acceptable. Keep commits scoped to one change.

Pull requests should include a short summary, test results, issue links when available, and
screenshots or recordings for visible UI changes. Note migrations, `.env` changes, or regenerated
client code.

## Gotchas

- The backend lint script runs both `mypy` and `ty` (a newer Python type checker). Both must pass.
- FastAPI's `app.frontend()` checks for the built frontend directory unless the process environment
  has `FASTAPI_ENV=development`; `backend/tests/conftest.py` sets that for pytest.
- Backend pytest inside the Compose stack: `docker compose exec backend bash scripts/tests-start.sh`
  (tests are mounted read-only by `compose.override.yml`, not baked into the image).
- `docker compose build` can take several minutes on a cold cache (`bun install` alone is ~2 min,
  then `uv sync` downloads). Run it with `--progress=plain` into a log file and in the background,
  and build just the `backend` service first when verifying the stack; a silent terminal is
  usually a slow network, not a deadlock.
- The Nuxt dev server runs on port 3000 and proxies `/api` to `http://localhost:8000`.
- `sentry-sdk` 3.x removed `enable_tracing`; tracing is configured with `traces_sample_rate`.
- The template's React Email workspace was removed; edit `backend/app/email-templates/*.html`
  directly with Jinja placeholders.
- Pre-commit hooks use `prek` (not the traditional `pre-commit` package). After installing with
  `uv run prek install -f`, hooks run automatically on `git commit`.
- Git worktrees do not check out ignored `node_modules`; run `scripts/setup-worktree.sh`.
- In i18n locale files, escape `@` in message text as `{'@'}` (e.g. `user{'@'}example.com`);
  vue-i18n treats a bare `@` as linked-message syntax and fails compilation. Escape `<` and `>` as
  `{'<'}...{'>'}` too: `i18n.compilation.strictMessage` is `true`, so a bare `<tag>` fails the build.
- Nuxt UI `USelect` items cannot use `""` as a value (reka-ui reserves it for clearing; opening the
  menu crashes with `Cannot set properties of null (setting '__vnode')`). Use a sentinel like
  `__ungrouped__` and map it to `null` on submit.
- The frontend stays on the default locale (`zh-cn`) rather than following the browser: `i18n`
  sets `detectBrowserLanguage: false`. Keep it off so a user with an English browser still opens
  the Chinese UI.
- `bun run typecheck` prints a `vue-router/volar/sfc-route-blocks` module-not-found stack to stderr
  from vue-tsc; ignore the noise and check the exit code.
- Nuxt DevTools stays off by default (`devtools.enabled` reads `NUXT_DEVTOOLS === 'true'`); without
  that flag Nuxt's onboarding dialog intercepts clicks in dev, breaking Playwright. Run
  `NUXT_DEVTOOLS=true bun run dev` when you actually need the panel.
- `User.model_validate(dict)` fails when the table model has an `items` relationship
  (`TypeError: Incompatible collection type: builtin_function_or_method is not list-like`):
  SQLModel's update wrapper reads `dict.items` as the relationship. Construct the table model
  with `User(**data)` in CRUD helpers instead of `model_validate(dict)`.
- Playwright locators must resolve uniquely: substring matches like `heading { name: '条目' }`
  also match "还没有任何条目" and `getByText('...')` can hit both a toast and its title. Use
  `exact: true` or a `data-testid` so parallel runs don't flake (CI's `retries: 2` can hide it).
  Toast stacking is covered in `CODING_STANDARDS.md`.
- Menu icons come from the database, so `@nuxt/icon` cannot scan them at build time: `nuxt.config.ts`
  sets `icon.provider: 'none'` and bundles the whole `@iconify-json/lucide` set locally via
  `clientBundle.icons`, with `clientBundle.sizeLimitKb: 0` (about 2300 icons / 720KB). The remote
  Iconify API is off. `frontend/modules/lucide-icons.ts` must import from `nuxt/kit` (`@nuxt/kit` is
  not resolvable from `frontend/`), writes `lucide-icon-names.ts` with `write: true`, and keeps
  `lucideIconNames` bare (`star`); `lucideCollectionIcons` adds the `lucide:` prefix for the bundle.
- `bun run dev` (and Playwright's `webServer`, which runs it when `PLAYWRIGHT_BASE_URL` is unset)
  empties `backend/app/frontend` on start. A backend started earlier then serves 500
  (`RuntimeError: Frontend fallback file 'index.html' does not exist`). Run `bun run build` again
  before serving or testing the production build.

## Security & Configuration Tips

Local configuration is read from `.env`. Replace default secrets such as `SECRET_KEY`,
`FIRST_SUPERUSER_PASSWORD`, and `POSTGRES_PASSWORD`, and do not commit real credentials.

## Agent skills

### Issue tracker

Issues and specs live as GitHub issues in `Xingwd/xadmin`, via the `gh` CLI. See
`docs/agents/issue-tracker.md`.

### Triage labels

Five canonical roles with default label strings (`needs-triage`, `needs-info`, `ready-for-agent`,
`ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.
