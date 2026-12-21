# XAdmin Frontend

Nuxt 4 single-page app (`ssr: false`) with Nuxt UI 4, `@nuxtjs/i18n`, Pinia + Pinia Colada, Tailwind CSS, and Zod.

## Layout

- `app/app.vue` — root component (`UApp`).
- `app/pages/login.vue` — email/password login.
- `app/pages/[...slug].vue` — catch-all route: resolves the current path against the menu tree returned by `/users/me`, then renders the component from `app/utils/menu-components.ts` (logical component name = menu code); `tab` menus render the component, `iframe` menus render an iframe, unknown paths render a page-level 404.
- `app/layouts/default.vue` — shell: sidebar menu, top bar (locale, color mode, user menu/logout), tab bar with context menu + trailing actions + fullscreen, mobile slideover.
- `app/middleware/auth.global.ts` — redirects unauthenticated requests to `/login?redirect=…`, bootstraps `/users/me` once per session, sends `/` to the home menu.
- `app/stores/user.ts` — user profile, `permissions`, `menus`, loaded flag; `fetchMe()` dedupes concurrent calls and is the only bootstrap entry point; `refreshMe()` re-fetches `/users/me` after menu structure changes so the sidebar updates immediately.
- `app/stores/tabs.ts` — open tabs, per-tab `generation` keys for KeepAlive cache reset, layout fullscreen.
- `app/composables/usePermission.ts` — the single button/row gating entry: `can(code)` reads `permissions` (`includes(code) || includes('*')`).
- `app/plugins/00.hey-api.client.ts` — configures the generated client (`baseUrl`, token from the `access_token` cookie) and maps 401 → clear session + login, 403 → error toast.
- `app/utils/menu-components.ts` — static registry of logical component names to lazy page imports.
- `app/views/…` — module pages. `app/views/system/users/` is the **gold-standard module** (one `index.vue` + one `UserFormModal.vue`); the remaining five system modules copy its structure verbatim — column definitions inline in the page, toolbar / paginator / column-visibility menu handwritten per page, no shared table/form framework. Module anatomy and rules live in issue #43; see `docs/decisions/README.md`.
- `app/views/system/permissions/` — permission catalog page (`index.vue`) plus `PermissionFormModal.vue`. The list is grouped by menu via TanStack `getGroupedRowModel` (client-side grouping key `menu_id` removed from the visible columns, group label from `menu_title`, groups expandable/collapsible, ungrouped items under “未分组”), searchable by code/title/description, paginated and sortable through `route.query`. Every row shows its origin badge (系统 / UI-only). System permissions can be edited (display metadata only — the code input is disabled with a hint) and have no delete button; UI-only permissions can be created and deleted. Create/edit uses `USelectMenu` over `GET /menus/options` (`useAsyncData` three-state guard: pending disables, error shows `UAlert` + retry and keeps the current `menu_id`). Gating: `system:permission:create` (add), `system:permission:update` (edit), `system:permission:delete` (delete). Grouped-table gotchas: the invisible `menu_id` grouping column uses `accessorFn` (a deliberate extension of #43's pure-data columns, since grouping needs a computed key); `UTable` also renders an empty `#expanded` row under every expanded group row unless `:ui="{ td: 'empty:p-0' }"` is set.
- `app/views/system/roles/` — role CRUD page plus `RoleFormModal.vue` with the permission tree (`UTree` + `#item-leading` `UCheckbox`, `propagate-select` + `bubble-select`; group nodes carry `kind: 'group'` and never enter the submitted `permission_ids`; catalog load failure shows `UAlert` + retry, disables save while pending, and skips `PUT /roles/{id}/permissions` on error while keeping existing grants).
- `app/views/system/menus/` — menu management page (`index.vue`) plus `MenuFormModal.vue`. The list is a paginated tree table (`UTable` + `get-sub-rows` / `expanded`, `get-row-id` = menu id, indent by `row.depth`, rows expandable/collapsible; `GET /menus/` returns `{data, count}` with top-level trees paged and each tree carrying its full subtree, quick search returns flat matches), searchable via `route.query`. Columns: title (tree toggle + indented label), code, icon (Iconify name + rendered icon), type badge (`tab` / `iframe` / `link` / directory), path or URL, weight, visibility permission title, status, actions. Gating: `system:menu:create` (add), `system:menu:update` (edit), `system:menu:delete` (delete). The form supports parent selection (options exclude self/descendants), title, code, item type (`dir` / `tab` / `iframe` / `link`), path, logical component name (blank = server fills `code`), URL, icon picked from the locally bundled lucide `i-lucide-*` set (`modules/lucide-icon-names.ts` generates a build-time name list so the icon JSON is not duplicated into the app chunk; `USelectMenu` virtualized), visibility permission, remark, weight, cache, status. Parent and permission candidates use `USelectMenu` over `GET /menus/options` / `GET /permissions/options` (`useAsyncData` three-state guard: pending disables, error shows `UAlert` + retry and keeps current ids). After any create/update/delete the page refreshes the list and calls `userStore.refreshMe()` so the sidebar reflects the new structure immediately. Delete confirm modal mentions that children are lifted to the deleted menu's parent.
- `modules/lucide-icon-names.ts` — Nuxt module that exposes the bundled lucide icon names as `#build/lucide-icon-names`.
- `app/utils/icon-options.ts` — menu icon options derived from the generated lucide name list.
- `app/client/` — generated by `bash scripts/generate-client.sh` (committed; do not hand-edit).
- `i18n/locales/{zh-cn,en}.ts` — one file per language ("whole package", no per-route lazy loading).
- `nuxt.config.ts` — modules, `ssr: false`, i18n strategy `no_prefix`, local lucide icon bundle.
- `playwright.config.ts`, `tests/` — Playwright e2e (see #46): `tests/helpers/{api,shell}.ts` (superuser API helpers + shell locators), `tests/auth.setup.ts`, `tests/users.spec.ts`, `tests/roles.spec.ts`, `tests/permissions.spec.ts`, `tests/menus.spec.ts`. Selectors prefer accessible names; `data-testid` uses `<page>-<target>` for composite controls only. Locale is pinned to `zh-cn` via the `xadmin_i18n_locale` cookie. Two e2e gotchas: a virtualized `USelectMenu` (e.g. the lucide icon picker) only renders visible options, so type into its search input to filter before clicking `getByRole('option', ...)`; and `@nuxt/icon` CSS mode renders the class as `iconify i-lucide:<name>` (colon, not dash), so assert on `data-icon` or `span.iconify` class instead of `.i-lucide-<name>`.

## Gold-standard users module

`app/views/system/users/index.vue` — toolbar (refresh, add, batch delete, debounced quick search, column visibility) + error alert + `UTable` (select column, manual sorting wired to URL, inline `SortButton` rendered via the `#<id>-header` slots, row selection, column visibility, per-column cell slots, inline `USwitch` for `is_active`) + `UPagination` + page-size `USelect` + one shared delete-confirm `UModal` for single and batch deletes.

`app/views/system/users/UserFormModal.vue` — `UModal` + `UForm` + Zod (`createSchema` / `editSchema`) + `USelectMenu` multi-select for roles (`useAsyncData` loads `readRoles({ skip: 0, limit: 200 })` on open; `pending` shows loading and disables the menu; `error` shows `UAlert` + retry and keeps existing role ids; the user's roles are merged into options so edit echoes names; `clear` allows emptying).

Invariants:

- `route.query` is the single source of query state (`page`, `limit`, `quick_search`, `order_by`, `order_direction`); defaults stay out of the URL; invalid values silently fall back; changes write back with `router.replace({ query })`.
- Changing search/sort/limit resets `page` to 1; any query change clears row selection.
- `usePermission().can(code)` is the only gating path: add `system:user:create`, edit/active-switch `system:user:update`, delete/batch delete `system:user:delete`. Unauthorized controls are hidden, not disabled. The current user's row hides the delete button.
- Create/edit submits in two calls (`POST`/`PUT /users/{id}` then `PUT /users/{id}/roles`); if the second call fails the modal closes, the list refreshes and an explicit toast tells the user to edit and retry.

## Commands

Run from the repository root (bun workspaces):

- `bun run dev` — Nuxt dev server at <http://localhost:3000> (API base defaults to `http://localhost:8000` in development; override with `NUXT_PUBLIC_API_BASE`).
- `bun run typecheck` — `nuxt typecheck` plus `tsc -p tsconfig.e2e.json --noEmit` for the Playwright tests.
- `bun run lint` — ESLint.
- `bun run check:i18n` — check zh-cn/en locale key parity and that every key is referenced in `app/`.
- `bun run generate` — produce the static SPA in `.output/public`; the backend serves it (`fallback="index.html"`).
- `bash scripts/generate-client.sh` — regenerate `frontend/app/client` from the backend OpenAPI schema.
- `bun run test` (from the repo root) / `bunx playwright test` (from `frontend/`) — run Playwright e2e against `http://localhost:8000` (same-origin static SPA served by the backend). Locally the config auto-starts the backend (migrate + seed + generate + copy static files + uvicorn) unless one is already listening; CI prepares and starts the backend in the `e2e` job and sets `CI=true`.
