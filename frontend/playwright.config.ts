import { defineConfig, devices } from '@playwright/test'

const baseURL = process.env.E2E_BASE_URL ?? 'http://localhost:8000'

export default defineConfig({
  testDir: './tests',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: process.env.CI ? 'blob' : 'list',
  use: {
    baseURL,
    locale: 'zh-CN',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'setup', testMatch: /auth\.setup\.ts/ },
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        storageState: 'playwright/.auth/user.json',
      },
      dependencies: ['setup'],
    },
  ],
  // 本地自动拉起后端（迁移 + 种子 + uvicorn + 静态前端同源托管）；CI 由 job 步骤显式准备并启动。
  webServer: process.env.CI
    ? undefined
    : {
        command: [
          'cd ../backend && uv run alembic upgrade head && uv run python app/initial_data.py',
          'cd .. && bun run --filter frontend generate',
          'mkdir -p backend/app/frontend && cp -r frontend/.output/public/. backend/app/frontend/',
          'cd backend && FASTAPI_ENV=development uv run uvicorn app.main:app --host 127.0.0.1 --port 8000',
        ].join(' && '),
        url: `${baseURL}/api/v1/utils/health-check/`,
        reuseExistingServer: true,
        timeout: 120_000,
      },
})
