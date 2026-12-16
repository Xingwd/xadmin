# XAdmin Frontend

Nuxt 4 single-page app (`ssr: false`) with Nuxt UI 4, `@nuxtjs/i18n`, Pinia + Pinia Colada, Tailwind CSS, and Zod.

The frontend is a **skeleton**: it renders a minimal page and a language switcher so you can verify the toolchain. No business pages exist yet.

## Layout

- `app/app.vue` — root component (`UApp` wrapper, language switcher).
- `app/assets/css/main.css` — Tailwind + Nuxt UI entry.
- `i18n/locales/{zh-cn,en}.ts` — one file per language ("whole package", no per-route lazy loading).
- `i18n/i18n.config.ts` — Vue I18n runtime options.
- `nuxt.config.ts` — modules, `ssr: false`, i18n strategy `no_prefix`.

## Commands

Run from the repository root (bun workspaces):

- `bun run dev` — Nuxt dev server at <http://localhost:3000>.
- `bun run typecheck` — `nuxt typecheck`.
- `bun run lint` — ESLint.
- `bun run generate` — produce the static SPA in `.output/public`; the backend Docker image serves it.
