# Dependency Versions

Core framework versions were verified as the latest stable releases on 2026-12-25.

- Backend: FastAPI 0.168.4, SQLModel 0.0.51, Pydantic 2.14.4, pydantic-settings 2.16.4,
  Alembic 1.20.1, psycopg 3.3.11, pytest 9.2.0, mypy 2.5.0, ty 1.5.0, Ruff 0.17.8.
- Frontend: Nuxt 4.7.1, `@nuxt/ui` 4.13.3, Vue 3.5.48, Pinia 4.1.1, `@pinia/nuxt` 1.0.4,
  `@nuxtjs/i18n` 10.8.0, Tailwind CSS 4.3.5, Zod 4.6.7, `@iconify-json/lucide` 1.2.169,
  `@hey-api/openapi-ts` 0.99.0, `@playwright/test` 1.66.1, TypeScript 6.0.3 (pinned; 7.1.2 is
  latest but incompatible with `vue-tsc`), `vue-tsc` 3.4.4, ESLint 10.17.0.
- Runtime/images: Python 3.14, Node 26.15.1 LTS (local toolchain; images use bun/Playwright),
  bun 1.5.0, uv 0.14.0, PostgreSQL 18, Mailpit (unpinned `latest`), Traefik v3.7, Playwright image
  v1.66.1-noble.
