# Coding Standards

Review-time rules that need judgement. Mechanical rules are enforced by Ruff, mypy, ty, ESLint,
Nuxt typecheck, and CI.

## Tests

- Frontend Playwright specs drive the UI through `page`; pure API assertions belong in backend
  pytest.
- Frontend Playwright specs cover user workflows; clean up rows they create when those rows would
  affect other suites, or restore the seeded baseline. Backend pytest restores the seed on teardown.
- Playwright locators must resolve to exactly one element: prefer `exact: true` or a `data-testid`
  over substring matches that also hit a heading, toast, or sibling label.
- Toasts stack: after two consecutive saves of the same kind, two identical success toasts coexist
  in the DOM and a second `getByText('...', { exact: true })` fails strict mode on slow runs (CI).
  After the first toast assertion, assert the dialog closing or the target row instead of repeating
  the toast assertion.
- Assertions must derive expected values from an independent source (a literal, the registry), not
  by recomputing them the way the code under test does; a test name must describe the behavior it
  actually exercises.
- Paginated tables: search for the target row before asserting on it; do not assume a seeded row
  appears on page 1 under the default sort.

## Frontend

- Use Nuxt UI native components and semantic tokens; do not build custom table/form frameworks.
- Use exact permission codes for button and menu gating; never derive permission semantics from
  route names or menu labels.
- Keep frontend permission codes in one shared constants module aligned with the backend
  `PermissionCode` registry; do not scatter raw code strings across pages and components.
- Do not hand-edit `frontend/app/client`; regenerate it from the OpenAPI schema.

## Documentation

- When a UI change alters an image referenced by `README.md`, update the screenshot in the same change.
