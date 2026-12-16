# Coding Standards

Review-time rules that need judgement. Mechanical rules are enforced by Ruff, mypy, ty, ESLint, Prettier, `vue-tsc`, and CI.

## Tests

- Every CRUD management page's Playwright suite covers its edit flow in addition to create/search; cover delete when the page exposes it.
- Tests clean up rows they create when those rows would affect other suites, or restore the seeded baseline. Backend pytest restores the seed on teardown.

## Frontend

- Form submit wrappers use the generated request/response types instead of `anyObj`, so `bun run typecheck` catches mis-wired fields.
- Button and menu gating uses exact permission codes through `v-permission` or `hasPermission`; never derive permission semantics from route names or menu labels.

## Documentation

- When a UI change alters an image referenced by `README.md`, update the screenshot in the same change.
