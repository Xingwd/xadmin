import { expect, test, request as playwrightRequest, type APIRequestContext, type Page, type Route } from '@playwright/test'
import {
  BASE_URL,
  createPrivateUser,
  createTestRole,
  deleteTestRole,
  deleteTestUser,
  grantRolePermissions,
  replaceUserRoles,
  superuserApi,
  uniqueSuffix,
} from './helpers/api'
import { expectToast, gotoOperationLogs, login, setLocaleCookie } from './helpers/shell'

function logRow(page: Page, text: string) {
  return page.getByRole('row').filter({ hasText: text })
}

async function userApi(email: string, password: string): Promise<APIRequestContext> {
  const context = await playwrightRequest.newContext({ baseURL: BASE_URL })
  try {
    const response = await context.post('/api/v1/login/access-token', {
      form: { username: email, password },
    })
    if (!response.ok()) {
      throw new Error(`user login failed: ${response.status()} ${await response.text()}`)
    }
    const body = await response.json() as { access_token: string }
    return playwrightRequest.newContext({
      baseURL: BASE_URL,
      extraHTTPHeaders: { Authorization: `Bearer ${body.access_token}` },
    })
  }
  finally {
    await context.dispose()
  }
}

async function findRoleIdByCode(
  api: APIRequestContext,
  code: string,
): Promise<string | null> {
  const response = await api.get('/api/v1/roles/', {
    params: { quick_search: code, limit: 50 },
  })
  if (!response.ok()) return null
  const body = await response.json() as { data: { id: string, code: string }[] }
  return body.data.find(role => role.code === code)?.id ?? null
}

async function filterByEmail(page: Page, email: string): Promise<void> {
  const input = page.getByTestId('operation-logs-filter-email')
  await input.fill(email)
  await expect.poll(() => new URL(page.url()).searchParams.get('user_email')).toBe(email)
}

function localDate(date: Date): string {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

async function filterByDateRange(page: Page, from: string, to: string): Promise<void> {
  await page.getByTestId('operation-logs-filter-from').fill(from)
  await expect.poll(() => new URL(page.url()).searchParams.get('created_at_from')).toBe(from)
  await page.getByTestId('operation-logs-filter-to').fill(to)
  await expect.poll(() => new URL(page.url()).searchParams.get('created_at_to')).toBe(to)
}

test.describe('操作日志', () => {
  test.beforeEach(async ({ page }) => {
    await gotoOperationLogs(page)
    await expect(page.getByTestId('operation-logs-table')).toBeVisible()
  })

  test('触发写操作后在日志页找到该记录', async ({ page }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    const user = await createPrivateUser()
    const marker = uniqueSuffix()
    const roleCode = `log_role_${marker}`
    let createdRoleId: string | null = null
    let actorApi: APIRequestContext | null = null
    try {
      await grantRolePermissions(api, role.id, ['system:role:create'])
      await replaceUserRoles(api, user.id, [role.id])
      actorApi = await userApi(user.email, user.password)

      const response = await actorApi.post('/api/v1/roles/', {
        data: { name: `Log Role ${marker}`, code: roleCode },
      })
      expect(response.status()).toBe(201)
      createdRoleId = await findRoleIdByCode(api, roleCode)

      await filterByEmail(page, user.email)
      const row = logRow(page, user.email).filter({ hasText: '/api/v1/roles/' })
      await expect(row).toHaveCount(1)
      await expect(row).toContainText('新增角色')
      await expect(row).toContainText('POST')
      await expect(row).toContainText('201')
      // 时间列有值
      await expect(row).toContainText(/\d{4}\/\d{1,2}\/\d{1,2}/)
    }
    finally {
      if (createdRoleId) await deleteTestRole(api, createdRoleId)
      await actorApi?.dispose()
      await deleteTestUser(api, user.id)
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('用户已被删除的日志仍可正常显示', async ({ page }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    try {
      // 登录成功会写一条该用户的日志
      const actorApi = await userApi(user.email, user.password)
      await actorApi.dispose()

      const deleted = await api.delete(`/api/v1/users/${user.id}`)
      expect(deleted.ok()).toBeTruthy()

      await filterByEmail(page, user.email)
      const row = logRow(page, user.email)
      await expect(row).toHaveCount(1)
      await expect(row).toContainText('登录')
      await expect(row).toContainText('/api/v1/login/access-token')
    }
    finally {
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('按用户邮箱筛选并支持清空筛选显示空态', async ({ page }) => {
    await filterByEmail(page, `missing_${uniqueSuffix()}@example.com`)
    await expect(page.getByTestId('operation-logs-empty')).toBeVisible()

    await page.getByRole('button', { name: '清空筛选' }).click()
    await expect(page).not.toHaveURL(/user_email/)
    await expect(page.getByTestId('operation-logs-table')).toBeVisible()
  })

  test('按时间范围筛选', async ({ page }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    try {
      const actorApi = await userApi(user.email, user.password)
      await actorApi.dispose()

      await filterByEmail(page, user.email)
      const today = localDate(new Date())
      await filterByDateRange(page, today, today)
      await expect(logRow(page, user.email)).toHaveCount(1)

      // 远早于任何日志的时间范围 → 空态
      await filterByDateRange(page, '2000-01-01', '2000-01-02')
      await expect(page.getByTestId('operation-logs-empty')).toBeVisible()

      // 清除筛选后恢复
      await page.getByRole('button', { name: '清空筛选' }).click()
      await expect(page).not.toHaveURL(/created_at_from/)
      await expect(page).not.toHaveURL(/user_email/)
    }
    finally {
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('分页与每页条数', async ({ page }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    const user = await createPrivateUser()
    const marker = uniqueSuffix()
    const createdRoleIds: string[] = []
    let actorApi: APIRequestContext | null = null
    try {
      await grantRolePermissions(api, role.id, ['system:role:create'])
      await replaceUserRoles(api, user.id, [role.id])
      actorApi = await userApi(user.email, user.password)
      // 登录 1 条 + 写操作 11 条 = 12 条
      for (let index = 0; index < 11; index++) {
        const code = `page_role_${marker}_${String(index).padStart(2, '0')}`
        const response = await actorApi.post('/api/v1/roles/', {
          data: { name: `Page Role ${marker} ${index}`, code },
        })
        expect(response.status()).toBe(201)
        const id = await findRoleIdByCode(api, code)
        if (id) createdRoleIds.push(id)
      }

      await filterByEmail(page, user.email)
      await expect(logRow(page, user.email)).toHaveCount(10)

      await page.getByRole('button', { name: '下一页' }).click()
      await expect(page).toHaveURL(/page=2/)
      await expect(logRow(page, user.email)).toHaveCount(2)

      await page.getByTestId('operation-logs-page-size').click()
      await page.getByRole('option', { name: '每页 20 条' }).click()
      await expect(page).toHaveURL(/limit=20/)
      await expect(page).not.toHaveURL(/page=/)
      await expect(logRow(page, user.email)).toHaveCount(12)
    }
    finally {
      for (const id of createdRoleIds) await deleteTestRole(api, id)
      await actorApi?.dispose()
      await deleteTestUser(api, user.id)
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('加载态可见', async ({ page }) => {
    let pending: Route | undefined
    await page.route('**/api/v1/operation-logs/**', (route) => {
      pending = route
    })
    try {
      await page.getByRole('button', { name: '刷新' }).click()
      await expect(page.getByTestId('operation-logs-table').locator('table')).toHaveAttribute('aria-busy', 'true')
      await pending?.continue()
      await expect(page.getByTestId('operation-logs-table').locator('table')).not.toHaveAttribute('aria-busy', 'true')
    }
    finally {
      await page.unroute('**/api/v1/operation-logs/**')
    }
  })

  test('查看详情弹窗与刷新', async ({ page }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    try {
      const actorApi = await userApi(user.email, user.password)
      await actorApi.dispose()

      await filterByEmail(page, user.email)
      const row = logRow(page, user.email)
      await expect(row).toHaveCount(1)
      await row.getByRole('button', { name: '查看详情' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()
      await expect(dialog).toContainText('日志详情')
      await expect(dialog.getByTestId('operation-logs-detail')).toContainText(user.email)
      await expect(dialog.getByTestId('operation-logs-detail')).toContainText('登录')
      await dialog.getByTestId('operation-logs-detail-close').click()
      await expect(dialog).toBeHidden()

      await page.getByRole('button', { name: '刷新' }).click()
      await expect(row).toHaveCount(1)
    }
    finally {
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('删除日志带确认', async ({ page }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    try {
      const actorApi = await userApi(user.email, user.password)
      await actorApi.dispose()

      await filterByEmail(page, user.email)
      const row = logRow(page, user.email)
      await expect(row).toHaveCount(1)
      await row.getByRole('button', { name: '删除' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()
      await dialog.getByRole('button', { name: '删除' }).click()
      await expectToast(page, '操作日志已删除')
      await expect(dialog).toBeHidden()
      await expect(page.getByTestId('operation-logs-empty')).toBeVisible()
    }
    finally {
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('只有读权限的用户看不到删除按钮', async ({ browser }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    const user = await createPrivateUser()
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await grantRolePermissions(api, role.id, ['system:operation-log:read'])
      await replaceUserRoles(api, user.id, [role.id])

      await login(page, user.email, user.password)
      await gotoOperationLogs(page)
      await expect(page.getByTestId('operation-logs-table')).toBeVisible()
      // 登录产生了一条日志，但没有删除权限
      await expect(logRow(page, user.email)).toHaveCount(1)
      await expect(page.getByRole('button', { name: '删除' })).toHaveCount(0)
      await expect(page.getByRole('button', { name: '查看详情' }).first()).toBeVisible()
    }
    finally {
      await context.close()
      await deleteTestUser(api, user.id)
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('未登录访问操作日志跳转登录页', async ({ browser }) => {
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await setLocaleCookie(page)
      await page.goto('/system/operation-logs')
      await expect.poll(() => new URL(page.url()).pathname).toBe('/login')
      expect(new URL(page.url()).searchParams.get('redirect')).toBe('/system/operation-logs')
    }
    finally {
      await context.close()
    }
  })
})
