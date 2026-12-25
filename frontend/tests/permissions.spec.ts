import type { APIRequestContext, Page } from '@playwright/test'
import { expect, test } from './fixtures'
import { firstSuperuser, firstSuperuserPassword } from './config'
import { randomEmail, randomPassword } from './utils/random'
import { createUser, getSuperuserHeaders, logInUser } from './utils/user'

test.use({ storageState: { cookies: [], origins: [] } })

const randomSuffix = () => Math.random().toString(36).substring(2, 10)

async function deletePermissionsByCode(request: APIRequestContext, codes: string[]) {
  if (codes.length === 0) return
  const headers = await getSuperuserHeaders(request)
  const response = await request.get('/api/v1/permissions/', {
    headers,
    params: { skip: 0, limit: 1000, active_only: false },
  })
  const { data } = (await response.json()) as { data: { id: string; code: string }[] }
  for (const permission of data) {
    if (codes.includes(permission.code)) {
      await request.delete(`/api/v1/permissions/${permission.id}`, { headers })
    }
  }
}

async function openCreatePermissionModal(page: Page) {
  await page.getByTestId('permission-add-button').click()
  await expect(page.getByRole('dialog')).toBeVisible()
}

test.describe('Permission catalog page (superuser)', () => {
  test.beforeEach(async ({ page }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)
    await page.goto('/system/permissions')
  })

  test('shows heading, toolbar and the permission catalog with origin tags', async ({
    page,
  }) => {
    await expect(page.getByRole('heading', { name: '权限管理' })).toBeVisible()
    await expect(page.getByTestId('permission-add-button')).toBeVisible()
    await expect(page.getByTestId('permission-search-input')).toBeVisible()
    await expect(page.getByTestId('permission-origin-filter')).toBeVisible()
    await expect(page.getByTestId('permissions-total')).toContainText('共')
    await expect(page.getByRole('row').filter({ hasText: 'system:menu:read' })).toBeVisible()

    await page.getByTestId('permission-search-input').fill('system:user:read')
    await page.getByTestId('permission-search-button').click()
    const row = page.getByRole('row').filter({ hasText: 'system:user:read' })
    await expect(row).toBeVisible()
    await expect(row).toContainText('查看用户')
    await expect(row).toContainText('用户管理')
    await expect(page.getByTestId('permission-origin-system:user:read')).toHaveText(
      '系统权限',
    )
  })

  test('creates, edits and deletes a UI-only permission', async ({ page, request }) => {
    const suffix = randomSuffix()
    const code = `ui:test-${suffix}:view`
    const title = `报表查看${suffix}`
    const updatedTitle = `报表导出${suffix}`
    try {
      await openCreatePermissionModal(page)
      await page.getByTestId('permission-code-input').fill(code)
      await page.getByTestId('permission-title-input').fill(title)
      await page.getByTestId('permission-description-input').fill('用于控制报表入口')
      await page.getByTestId('permission-menu-select').click()
      await page.getByRole('option', { name: '用户管理' }).click()
      await page.getByTestId('permission-save-button').click()

      await expect(page.getByText('权限创建成功', { exact: true })).toBeVisible()
      await expect(page.getByRole('dialog')).not.toBeVisible()

      await page.getByTestId('permission-search-input').fill(code)
      await page.getByTestId('permission-search-button').click()
      const row = page.getByRole('row').filter({ hasText: code })
      await expect(row).toBeVisible()
      await expect(row).toContainText(title)
      await expect(row).toContainText('用于控制报表入口')
      await expect(row).toContainText('用户管理')
      await expect(page.getByTestId(`permission-origin-${code}`)).toHaveText(
        'UI-only 权限',
      )

      await row.getByTestId(`permission-actions-${code}`).click()
      await page.getByRole('menuitem', { name: '编辑权限' }).click()
      await expect(page.getByRole('dialog')).toBeVisible()
      await expect(page.getByTestId('permission-code-input')).toBeDisabled()
      await page.getByTestId('permission-title-input').fill(updatedTitle)
      await page.getByTestId('permission-save-button').click()

      await expect(page.getByText('权限更新成功', { exact: true })).toBeVisible()
      const updatedRow = page.getByRole('row').filter({ hasText: code })
      await expect(updatedRow).toContainText(updatedTitle)

      await updatedRow.getByTestId(`permission-actions-${code}`).click()
      await page.getByRole('menuitem', { name: '删除权限' }).click()
      await page.getByTestId('permission-delete-confirm').click()

      await expect(page.getByText('权限删除成功', { exact: true })).toBeVisible()
      await expect(page.getByRole('row').filter({ hasText: code })).not.toBeVisible()
    } finally {
      await deletePermissionsByCode(request, [code])
    }
  })

  test('edits a system permission display metadata but cannot delete it', async ({
    page,
    request,
  }) => {
    const headers = await getSuperuserHeaders(request)
    const listResponse = await request.get('/api/v1/permissions/', {
      headers,
      params: { quick_search: 'system:user:read' },
    })
    const { data } = (await listResponse.json()) as {
      data: { id: string; title: string }[]
    }
    const original = data[0]!
    const updatedTitle = '查看用户（已修改）'
    try {
      await page.getByTestId('permission-search-input').fill('system:user:read')
      await page.getByTestId('permission-search-button').click()

      const row = page.getByRole('row').filter({ hasText: 'system:user:read' })
      await expect(row).toBeVisible()
      await row.getByTestId('permission-actions-system:user:read').click()
      await expect(page.getByRole('menuitem', { name: '编辑权限' })).toBeVisible()
      await expect(page.getByRole('menuitem', { name: '删除权限' })).toHaveCount(0)
      await page.getByRole('menuitem', { name: '编辑权限' }).click()

      await expect(page.getByRole('dialog')).toBeVisible()
      const codeInput = page.getByTestId('permission-code-input')
      await expect(codeInput).toBeDisabled()
      await expect(codeInput).toHaveValue('system:user:read')
      await expect(page.getByTestId('permission-title-input')).toHaveValue(original.title)
      await page.getByTestId('permission-title-input').fill(updatedTitle)
      await page.getByTestId('permission-save-button').click()

      await expect(page.getByText('权限更新成功', { exact: true })).toBeVisible()
      await expect(page.getByRole('row').filter({ hasText: 'system:user:read' })).toContainText(
        updatedTitle,
      )
    } finally {
      await request.put(`/api/v1/permissions/${original.id}`, {
        headers,
        data: { title: original.title },
      })
    }
  })

  test('filters permissions by origin', async ({ page, request }) => {
    const suffix = randomSuffix()
    const code = `ui:filter-${suffix}:view`
    try {
      const headers = await getSuperuserHeaders(request)
      const create = await request.post('/api/v1/permissions/', {
        headers,
        data: { code, title: `来源筛选${suffix}` },
      })
      expect(create.status()).toBe(201)
      await page.reload()

      await page.getByTestId('permission-origin-filter').click()
      await page.getByRole('option', { name: 'UI-only 权限' }).click()

      const customRow = page.getByRole('row').filter({ hasText: code })
      await expect(customRow).toBeVisible()
      await expect(
        page.getByRole('row').filter({ hasText: 'system:menu:read' }),
      ).toHaveCount(0)
      await expect(page.getByTestId(`permission-origin-${code}`)).toHaveText(
        'UI-only 权限',
      )

      await page.getByTestId('permission-origin-filter').click()
      await page.getByRole('option', { name: '系统权限' }).click()
      await expect(
        page.getByRole('row').filter({ hasText: 'system:menu:read' }),
      ).toBeVisible()
      await expect(page.getByRole('row').filter({ hasText: code })).toHaveCount(0)
    } finally {
      await deletePermissionsByCode(request, [code])
    }
  })

  test('returns to the previous page after deleting the last row on a page', async ({
    page,
    request,
  }) => {
    const prefix = `ui:page-${randomSuffix()}`
    const codes = Array.from({ length: 11 }, (_, index) => `${prefix}-${index}:view`)
    try {
      const headers = await getSuperuserHeaders(request)
      for (const code of codes) {
        const create = await request.post('/api/v1/permissions/', {
          headers,
          data: { code, title: `分页权限 ${code}` },
        })
        expect(create.status()).toBe(201)
      }
      await page.reload()

      await page.getByTestId('permission-search-input').fill(prefix)
      await page.getByTestId('permission-search-button').click()
      await expect(page.getByTestId('permissions-total')).toContainText('共 11 条')

      await page.getByRole('button', { name: '第 2 页' }).click()
      const list = await request.get('/api/v1/permissions/', {
        headers,
        params: {
          quick_search: prefix,
          skip: 10,
          limit: 10,
          order_by: 'code',
          order_direction: 'asc',
          active_only: false,
        },
      })
      const { data: pageTwo } = (await list.json()) as { data: { code: string }[] }
      const lastCode = pageTwo[0]!.code
      const lastRow = page.getByRole('row').filter({ hasText: lastCode })
      await expect(lastRow).toBeVisible()
      await lastRow.getByTestId(`permission-actions-${lastCode}`).click()
      await page.getByRole('menuitem', { name: '删除权限' }).click()
      await page.getByTestId('permission-delete-confirm').click()

      await expect(page.getByText('权限删除成功', { exact: true })).toBeVisible()
      await expect(page.getByTestId('permissions-total')).toContainText('共 10 条')
      await expect(
        page.getByRole('row').filter({ hasText: codes[0]! }),
      ).toBeVisible()
    } finally {
      await deletePermissionsByCode(request, codes)
    }
  })

  test('searches permissions by keyword', async ({ page, request }) => {
    const suffix = randomSuffix()
    const code = `ui:search-${suffix}:view`
    try {
      const headers = await getSuperuserHeaders(request)
      const create = await request.post('/api/v1/permissions/', {
        headers,
        data: { code, title: `搜索权限${suffix}` },
      })
      expect(create.status()).toBe(201)
      await page.reload()

      await page.getByTestId('permission-search-input').fill(suffix)
      await page.getByTestId('permission-search-button').click()
      await expect(page.getByRole('row').filter({ hasText: code })).toBeVisible()
      await expect(page.getByTestId('permissions-total')).toContainText('共 1 条')
    } finally {
      await deletePermissionsByCode(request, [code])
    }
  })
})

test.describe('Permission catalog enforcement', () => {
  test('read-only permission manager sees no add or delete controls', async ({
    page,
    request,
    createdUsers,
  }) => {
    const suffix = randomSuffix()
    const roleCode = `test_permission_readonly_${suffix}`
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)

    const headers = await getSuperuserHeaders(request)
    const optionsResponse = await request.get('/api/v1/permissions/options', { headers })
    const options = (await optionsResponse.json()) as { id: string; code: string }[]
    const readPermission = options.find((item) => item.code === 'system:permission:read')!
    const createRole = await request.post('/api/v1/roles/', {
      headers,
      data: { name: `权限只读角色${suffix}`, code: roleCode },
    })
    const role = (await createRole.json()) as { id: string }
    await request.put(`/api/v1/roles/${role.id}/permissions`, {
      headers,
      data: { permission_ids: [readPermission.id] },
    })

    const user = await createUser(request, { email, password })
    await request.put(`/api/v1/users/${user.id}/roles`, {
      headers,
      data: { role_ids: [role.id] },
    })

    try {
      await logInUser(page, email, password)
      await page.goto('/system/permissions')
      await expect(page.getByRole('heading', { name: '权限管理' })).toBeVisible()
      await expect(page.getByTestId('permission-add-button')).toHaveCount(0)

      await page.getByTestId('permission-search-input').fill('system:user:read')
      await page.getByTestId('permission-search-button').click()
      const row = page.getByRole('row').filter({ hasText: 'system:user:read' })
      await expect(row).toBeVisible()
      await expect(
        row.getByTestId('permission-actions-system:user:read'),
      ).toHaveCount(0)
    } finally {
      await request.delete(`/api/v1/roles/${role.id}`, { headers })
    }
  })

  test('user without permission is redirected and sees no sidebar link', async ({
    page,
    request,
    createdUsers,
  }) => {
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)
    await createUser(request, { email, password })

    await logInUser(page, email, password)
    await expect(
      page
        .getByRole('navigation', { name: '主导航' })
        .getByRole('link', { name: '权限管理', exact: true }),
    ).toHaveCount(0)

    await page.goto('/system/permissions')
    await page.waitForURL('/')
  })
})
