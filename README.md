# XAdmin

XAdmin is a full-stack admin application forked from
[Full Stack FastAPI Template](https://github.com/fastapi/full-stack-fastapi-template) on the
long-lived `rebuild/fastapi-nuxt` branch. See [UPSTREAM.md](./UPSTREAM.md) for the exact upstream
baseline. `master` is the single trunk; the rebuild branch merges back with a merge commit once it
reaches parity.

## Technology Stack and Features

- ⚡ [**FastAPI**](https://fastapi.tiangolo.com) for the Python backend API.
  - 🧰 [SQLModel](https://sqlmodel.tiangolo.com) for the Python SQL database interactions (ORM).
  - 🔍 [Pydantic](https://docs.pydantic.dev), used by FastAPI, for the data validation and settings management.
  - 💾 [PostgreSQL](https://www.postgresql.org) as the SQL database.
- 🚀 [Nuxt](https://nuxt.com/) + [Nuxt UI](https://ui.nuxt.com/) for the frontend.
  - 🧩 Built as a static SPA (`ssr: false`) and served by FastAPI on the same domain as the API.
  - 💃 Using Vue 3, TypeScript, Pinia, `@nuxtjs/i18n`, and Tailwind CSS 4.
  - 🤖 An automatically generated frontend client.
  - 🧪 [Playwright](https://playwright.dev) for end-to-end testing.
  - 🦇 Dark mode support via Nuxt UI and `@nuxtjs/color-mode`.
- 🐋 [Docker Compose](https://www.docker.com) for local services and self-hosted deployment.
  - 📞 [Traefik](https://traefik.io) as a reverse proxy with automatic HTTPS.
- 🔒 Secure password hashing by default.
- 🔑 JWT (JSON Web Token) authentication.
- 📫 Email-based password recovery and Jinja email templates.
- 📬 [Mailpit](https://mailpit.axllent.org) for local email testing during development.
- ✅ Tests with [Pytest](https://pytest.org).
- 🏭 CI (continuous integration) based on GitHub Actions (triggers on `master` and `rebuild/**`).

### Interaction with the API

- Swagger UI: <http://localhost:8000/docs>

## Backend Development

Backend docs: [backend/README.md](./backend/README.md).

## Frontend Development

Frontend docs: [frontend/README.md](./frontend/README.md).

## Development

General development docs: [development.md](./development.md).

Deployment with Docker Compose: [deployment-docker-compose.md](./deployment-docker-compose.md).

## License

XAdmin is licensed under the terms of the MIT license.
