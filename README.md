# XAdmin

XAdmin is a full-stack admin app. The backend is FastAPI + SQLModel + PostgreSQL; the frontend is a Nuxt 4 single-page app (`ssr: false`) served same-origin by the backend.

This repository is a rebuild on top of [`fastapi/full-stack-fastapi-template`](https://github.com/fastapi/full-stack-fastapi-template) pinned at `a79cf1c`. The upstream baseline and every intentional divergence are recorded in [UPSTREAM.md](./UPSTREAM.md).

## Technology Stack

- ⚡ [**FastAPI**](https://fastapi.tiangolo.com) for the Python backend API.
  - 🧰 [SQLModel](https://sqlmodel.tiangolo.com) for the ORM.
  - 🔍 [Pydantic](https://docs.pydantic.dev) for data validation and settings.
  - 💾 [PostgreSQL](https://www.postgresql.org) as the SQL database.
- 🚀 [Nuxt 4](https://nuxt.com) + [Nuxt UI 4](https://ui.nuxt.com) for the frontend.
  - 🧩 Built as a static SPA and served by FastAPI on the same origin as the API.
  - 🌐 `@nuxtjs/i18n` with `zh-cn` + `en`.
  - 🎨 [Tailwind CSS](https://tailwindcss.com), TypeScript, Zod.
- 🐋 [Docker Compose](https://www.docker.com) for local services and self-hosted deployment.
  - 📞 [Traefik](https://traefik.io) as a reverse proxy with automatic HTTPS.
- 🔒 Secure password hashing, JWT authentication, email-based password recovery.
- 📬 [Mailpit](https://mailpit.axllent.org) for local email testing during development.
- ✅ Tests with [Pytest](https://pytest.org).

> **Current state:** the rebuild is complete on `rebuild/template-nuxt`: canonical RBAC backend, the system modules (users / roles / permissions / menus / operation logs), login, profile and home dashboard on Nuxt 4 + Nuxt UI, with backend pytest and Playwright e2e in CI.

## Development

Start the database, then run the backend and frontend dev servers:

```bash
docker compose up -d db
bun run dev:backend   # http://localhost:8000
bun run dev:frontend  # http://localhost:3000
```

Or run the whole stack in Docker Compose:

```bash
docker compose watch
```

General development docs: [development.md](./development.md).

## Backend Development

Backend docs: [backend/README.md](./backend/README.md).

## Deployment

FastAPI Cloud deployment: [deployment.md](./deployment.md).

Self-hosted deployment with Docker Compose: [deployment-docker-compose.md](./deployment-docker-compose.md).

## License

MIT. The upstream template is licensed under the terms of the MIT license.
