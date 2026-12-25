# Coding Standards

Review-time rules that need judgement. Mechanical rules are enforced by Ruff, mypy, ty, ESLint,
Nuxt typecheck, and CI.

## Tests

- Frontend Playwright specs drive the UI through `page`; pure API assertions belong in backend
  pytest.
- Frontend Playwright specs cover user workflows; clean up rows they create when those rows would
  affect other suites, or restore the seeded baseline. Backend pytest restores the seed on teardown.

## Frontend

- Use Nuxt UI native components and semantic tokens; do not build custom table/form frameworks.
- Use exact permission codes for button and menu gating; never derive permission semantics from
  route names or menu labels.
- Do not hand-edit `frontend/app/client`; regenerate it from the OpenAPI schema.

## Documentation

- When a UI change alters an image referenced by `README.md`, update the screenshot in the same change.
