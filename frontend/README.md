# FastAPI Project - Frontend

The frontend is built with [Nuxt](https://nuxt.com/), [Vue](https://vuejs.org/),
[Nuxt UI](https://ui.nuxt.com/), [Pinia](https://pinia.vuejs.org/), [`@nuxtjs/i18n`](https://i18n.nuxtjs.org/),
[TypeScript](https://www.typescriptlang.org/), and [Tailwind CSS](https://tailwindcss.com/).

## Requirements

- [Bun](https://bun.sh/)

## Quick Start

From the project root, install the dependencies and start the frontend development server:

```bash
bun install
bun run dev
```

Then open <http://localhost:3000/> in your browser. The Nuxt dev server proxies `/api` to the
backend at `http://localhost:8000`.

Run `uv run bash scripts/prestart.sh` and `uv run fastapi dev` from the `backend` directory, with
PostgreSQL running in Docker Compose. See [../development.md](../development.md) for the complete
setup.

To serve the frontend with FastAPI, run `bun run build` from the `frontend` directory and open
`http://localhost:8000`.

Check `frontend/package.json` to see the other available commands.

## Using a Remote API

By default, the built frontend uses the same origin as the FastAPI app. To point the Nuxt dev
server at a different API, set `NUXT_PUBLIC_API_BASE` in `frontend/.env`:

```env
NUXT_PUBLIC_API_BASE=https://my-domain.example.com
```

## Generate Client

From the project root, run the script:

```bash
bash ./scripts/generate-client.sh
```

Commit the changes. The generated client is written to `frontend/app/client`.

## Code Structure

- `frontend/app` - The Nuxt application:
  - `pages` - Auth pages (`login`, `signup`, `recover-password`, `reset-password`) and a single
    catch-all page that resolves every authenticated path against the user's visible menu tree
    (`/users/me`). Unknown paths and missing logical components render 404.
  - `views` - Page components registered by logical component name in
    `utils/view-registry.ts` (e.g. `system.menus`, `system.operation-logs`,
    `routine.user-info`).
  - `layouts/default.vue` - Authenticated app shell (`UDashboardGroup` with `AppSidebar` and a
    navbar driven by the menu tree); auth pages and the 404 page opt out of the layout.
  - `components` - `AppSidebar`, `UserMenu`, `MenuIframeView`, and per-feature components under
    `Menus/`, `Items/`, `Admin/`, `Roles/`, `Permissions/`, `OperationLogs/`, and
    `UserSettings/`.
  - `middleware/auth.global.ts` - Login guard; menu-driven route reachability and standalone 404
    layout selection.
  - `modules/lucide-icons.ts` - Exposes the bundled Lucide icon names to the menu icon picker
    (icons are bundled locally from `@iconify-json/lucide`, no remote Iconify API).
  - `stores/auth.ts` - Token persistence and auth/user API wrappers.
  - `client` - Generated API client (do not hand-edit).
- `frontend/i18n/locales` - Locale message files (`zh-cn` default, `en`).
- `frontend/public` - Static assets.
- `frontend/tests` - Playwright end-to-end tests.

## End-to-End Testing with Playwright

Start the Docker Compose stack, then run the tests:

```bash
docker compose run --rm backend bash scripts/prestart.sh
docker compose up -d --wait backend mailpit
cd frontend && PLAYWRIGHT_BASE_URL=http://localhost:8000 bunx playwright test
```

You can also run your tests in UI mode:

```bash
bunx playwright test --ui
```

To stop and remove the Docker Compose stack and clean the data created in tests:

```bash
docker compose down -v
```
