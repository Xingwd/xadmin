import type { APIRequestContext } from '@playwright/test'
import { expect, test } from './fixtures'
import { firstSuperuser, firstSuperuserPassword } from './config'
import { randomEmail, randomPassword } from './utils/random'
import { getSuperuserHeaders, logInUser } from './utils/user'

test.use({ storageState: { cookies: [], origins: [] } })

const randomSuffix = () => Math.random().toString(36).substring(2, 10)

type LogItem = { id: string; title: string | null; username: string | null }

async function deleteLogsByUsername(
  request: APIRequestContext,
  username: string,
) {
  const headers = await getSuperuserHeaders(request)
  const response = await request.get('/api/v1/operation-logs/', {
    headers,
    params: { quick_search: username, skip: 0, limit: 1000 },
  })
  if (!response.ok()) return
  const { data } = (await response.json()) as { data: LogItem[] }
  const ids = data.filter((log) => log.username === username).map((log) => log.id)
  if (ids.length > 0) {
    await request.post('/api/v1/operation-logs/batch-delete', {
      headers,
      data: { ids },
    })
  }
}

async function deleteRoleByCode(request: APIRequestContext, code: string) {
  const headers = await getSuperuserHeaders(request)
  const response = await request.get('/api/v1/roles/', {
    headers,
    params: { quick_search: code, skip: 0, limit: 100 },
  })
  const { data } = (await response.json()) as { data: { id: string; code: string }[] }
  for (const role of data) {
    if (role.code === code) {
      await request.delete(`/api/v1/roles/${role.id}`, { headers })
    }
  }
}

/**
 * Create an isolated operator with the given permission codes, sign it in
 * through the API (which writes a login audit record) and return the pieces
 * needed to clean up afterwards and to drive further actions as that user.
 */
async function createOperator(
  request: APIRequestContext,
  permissionCodes: string[],
) {
  const suffix = randomSuffix()
  const headers = await getSuperuserHeaders(request)
  const username = `oplog_${suffix}`
  const email = randomEmail()
  const password = randomPassword()
  const roleCode = `oplog_role_${suffix}`

  const userResponse = await request.post('/api/v1/users/', {
    headers,
    data: { email, password, username },
  })
  if (!userResponse.ok()) {
    throw new Error(`Could not create operator: ${await userResponse.text()}`)
  }
  const user = (await userResponse.json()) as { id: string; username: string }

  const optionsResponse = await request.get('/api/v1/permissions/options', { headers })
  const options = (await optionsResponse.json()) as { id: string; code: string }[]
  const permissionIds = options
    .filter((option) => permissionCodes.includes(option.code))
    .map((option) => option.id)

  const roleResponse = await request.post('/api/v1/roles/', {
    headers,
    data: { name: `操作日志角色${suffix}`, code: roleCode },
  })
  const role = (await roleResponse.json()) as { id: string }
  await request.put(`/api/v1/roles/${role.id}/permissions`, {
    headers,
    data: { permission_ids: permissionIds },
  })
  await request.put(`/api/v1/users/${user.id}/roles`, {
    headers,
    data: { role_ids: [role.id] },
  })

  const loginResponse = await request.post('/api/v1/login/access-token', {
    form: { username, password },
  })
  const { access_token } = (await loginResponse.json()) as { access_token: string }

  return {
    username,
    userId: user.id,
    userHeaders: { Authorization: `Bearer ${access_token}` },
    email,
    cleanup: async () => {
      await deleteLogsByUsername(request, username)
      await deleteRoleByCode(request, roleCode)
    },
  }
}

async function createRoleAs(
  request: APIRequestContext,
  headers: Record<string, string>,
) {
  const code = `oplog_target_${randomSuffix()}`
  const response = await request.post('/api/v1/roles/', {
    headers,
    data: { name: `日志目标角色${code}`, code },
  })
  if (!response.ok()) {
    throw new Error(`Could not create target role: ${await response.text()}`)
  }
  return (await response.json()) as { id: string; code: string }
}

test.describe('Operation logs page (superuser)', () => {
  test.beforeEach(async ({ page }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)
    await page.goto('/system/operation-logs')
  })

  test('shows heading, toolbar and logs written by a permission-protected write', async ({
    page,
    request,
    createdUsers,
  }) => {
    const operator = await createOperator(request, ['system:role:create'])
    createdUsers.push(operator.email)
    let targetCode: string | null = null
    try {
      const target = await createRoleAs(request, operator.userHeaders)
      targetCode = target.code

      await page.getByTestId('operation-log-search-input').fill(operator.username)
      await page.getByTestId('operation-log-search-button').click()

      await expect(page.getByRole('heading', { name: '操作日志' })).toBeVisible()
      await expect(page.getByTestId('operation-logs-total')).toContainText('共 2 条')

      const createRow = page.getByRole('row').filter({ hasText: '新增角色' })
      await expect(createRow).toBeVisible()
      await expect(createRow).toContainText(operator.username)
      await expect(createRow).toContainText('POST')
      await expect(createRow).toContainText('/api/v1/roles/')
      await expect(createRow).toContainText('201')
      await expect(createRow).toContainText('system.roles')

      // 时间按当前 locale（zh-CN）格式化为 YYYY/MM/DD HH:mm:ss
      await expect(createRow).toContainText(/\d{4}\/\d{2}\/\d{2} \d{2}:\d{2}:\d{2}/)

      const loginRow = page.getByRole('row').filter({ hasText: '登录' })
      await expect(loginRow).toBeVisible()
      await expect(loginRow).toContainText('/api/v1/login/access-token')
    } finally {
      if (targetCode) await deleteRoleByCode(request, targetCode)
      await operator.cleanup()
    }
  })

  test('shows full detail in the modal', async ({ page, request, createdUsers }) => {
    const operator = await createOperator(request, ['system:role:create'])
    createdUsers.push(operator.email)
    let targetCode: string | null = null
    try {
      const target = await createRoleAs(request, operator.userHeaders)
      targetCode = target.code

      await page.getByTestId('operation-log-search-input').fill(operator.username)
      await page.getByTestId('operation-log-search-button').click()

      const createRow = page.getByRole('row').filter({ hasText: '新增角色' })
      await createRow.getByRole('button', { name: '操作' }).click()
      await page.getByRole('menuitem', { name: '查看详情' }).click()

      await expect(page.getByTestId('operation-log-detail')).toBeVisible()
      await expect(page.getByTestId('operation-log-detail-username')).toHaveText(
        operator.username,
      )
      await expect(page.getByTestId('operation-log-detail-title')).toHaveText('新增角色')
      await expect(page.getByTestId('operation-log-detail-request_method')).toHaveText('POST')
      await expect(page.getByTestId('operation-log-detail-request_path')).toHaveText(
        '/api/v1/roles/',
      )
      await expect(page.getByTestId('operation-log-detail-response_status_code')).toHaveText(
        '201',
      )
      await expect(page.getByTestId('operation-log-detail-permission_code')).toHaveText(
        'system:role:create',
      )
      await expect(page.getByTestId('operation-log-detail-menu_code')).toHaveText(
        'system.roles',
      )
      await expect(page.getByTestId('operation-log-detail-created_at')).toContainText(
        /\d{4}\/\d{2}\/\d{2} \d{2}:\d{2}:\d{2}/,
      )
      await expect(page.getByTestId('operation-log-detail-user_id')).toHaveText(
        operator.userId,
      )
    } finally {
      await page.keyboard.press('Escape')
      if (targetCode) await deleteRoleByCode(request, targetCode)
      await operator.cleanup()
    }
  })

  test('filters by request method and status class', async ({ page, request, createdUsers }) => {
    const operator = await createOperator(request, ['system:role:create'])
    createdUsers.push(operator.email)
    let targetCode: string | null = null
    try {
      const target = await createRoleAs(request, operator.userHeaders)
      targetCode = target.code

      await page.getByTestId('operation-log-search-input').fill(operator.username)
      await page.getByTestId('operation-log-search-button').click()
      await expect(page.getByTestId('operation-logs-total')).toContainText('共 2 条')

      await page.getByTestId('operation-log-status-filter').click()
      await page.getByRole('option', { name: '2xx 成功' }).click()
      await expect(page.getByRole('row').filter({ hasText: '新增角色' })).toBeVisible()
      await expect(page.getByRole('row').filter({ hasText: '登录' })).toBeVisible()
      await expect(page.getByTestId('operation-logs-total')).toContainText('共 2 条')

      await page.getByTestId('operation-log-status-filter').click()
      await page.getByRole('option', { name: '4xx 客户端错误' }).click()
      await expect(page.getByRole('row').filter({ hasText: '新增角色' })).toHaveCount(0)
      await expect(page.getByText('暂无操作日志', { exact: true })).toBeVisible()

      // 重置同时清除搜索与筛选，再按操作人重新搜索以验证请求方法筛选
      await page.getByTestId('operation-log-reset-button').click()
      await page.getByTestId('operation-log-search-input').fill(operator.username)
      await page.getByTestId('operation-log-search-button').click()
      await page.getByTestId('operation-log-method-filter').click()
      await page.getByRole('option', { name: 'POST', exact: true }).click()
      await expect(page.getByTestId('operation-logs-total')).toContainText('共 2 条')
    } finally {
      if (targetCode) await deleteRoleByCode(request, targetCode)
      await operator.cleanup()
    }
  })

  test('deletes a single log and a batch of logs', async ({ page, request, createdUsers }) => {
    const operator = await createOperator(request, ['system:role:create'])
    createdUsers.push(operator.email)
    let targetCode: string | null = null
    try {
      const target = await createRoleAs(request, operator.userHeaders)
      targetCode = target.code

      await page.getByTestId('operation-log-search-input').fill(operator.username)
      await page.getByTestId('operation-log-search-button').click()
      await expect(page.getByTestId('operation-logs-total')).toContainText('共 2 条')

      // 单条删除：删掉登录记录
      const loginRow = page.getByRole('row').filter({ hasText: '登录' })
      await loginRow.getByRole('button', { name: '操作' }).click()
      await page.getByRole('menuitem', { name: '删除日志' }).click()
      await page.getByTestId('operation-log-delete-confirm').click()

      await expect(page.getByText('操作日志删除成功', { exact: true })).toBeVisible()
      await expect(page.getByTestId('operation-logs-total')).toContainText('共 1 条')

      // 批量删除：选中剩余记录
      await page.getByTestId('operation-log-select-all').click()
      await page.getByTestId('operation-log-batch-delete-button').click()
      await page.getByTestId('operation-log-batch-delete-confirm').click()

      await expect(page.getByText('操作日志批量删除成功', { exact: true })).toBeVisible()
      await expect(page.getByText('暂无操作日志', { exact: true })).toBeVisible()
    } finally {
      if (targetCode) await deleteRoleByCode(request, targetCode)
      await operator.cleanup()
    }
  })
})
