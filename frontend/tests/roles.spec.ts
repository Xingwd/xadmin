import type { APIRequestContext, Page } from '@playwright/test'
import { expect, test } from './fixtures'
import { firstSuperuser, firstSuperuserPassword } from './config'
import { randomEmail, randomPassword } from './utils/random'
import { createUser, getSuperuserHeaders, logInUser } from './utils/user'

test.use({ storageState: { cookies: [], origins: [] } })

const randomSuffix = () => Math.random().toString(36).substring(2, 10)

async function deleteRolesByCode(request: APIRequestContext, codes: string[]) {
  if (codes.length === 0) return
  const headers = await getSuperuserHeaders(request)
  const response = await request.get('/api/v1/roles/', {
    headers,
    params: { skip: 0, limit: 1000 },
  })
  const { data } = (await response.json()) as { data: { id: string; code: string }[] }
  for (const role of data) {
    if (codes.includes(role.code)) {
      await request.delete(`/api/v1/roles/${role.id}`, { headers })
    }
  }
}

async function getPermissionOptions(request: APIRequestContext) {
  const headers = await getSuperuserHeaders(request)
  const response = await request.get('/api/v1/permissions/options', { headers })
  return (await response.json()) as {
    id: string
    code: string
    title: string
    menu_title?: string | null
  }[]
}

async function openCreateRoleModal(page: Page) {
  await page.getByTestId('role-add-button').click()
  await expect(page.getByRole('dialog')).toBeVisible()
}

test.describe('Roles page (superuser)', () => {
  test.beforeEach(async ({ page }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)
    await page.goto('/system/roles')
  })

  test('shows heading, toolbar and role table', async ({ page, request }) => {
    const suffix = randomSuffix()
    const code = `test_role_toolbar_${suffix}`
    try {
      const headers = await getSuperuserHeaders(request)
      await request.post('/api/v1/roles/', {
        headers,
        data: { name: `工具栏角色${suffix}`, code },
      })
      await page.reload()

      await expect(page.getByRole('heading', { name: '角色管理' })).toBeVisible()
      await expect(page.getByTestId('role-add-button')).toBeVisible()
      await expect(page.getByTestId('role-search-input')).toBeVisible()
      await expect(page.getByTestId('role-batch-delete-button')).toBeVisible()
      await expect(page.getByTestId('roles-total')).toContainText('共')
      await expect(page.getByRole('row').filter({ hasText: code })).toBeVisible()
    } finally {
      await deleteRolesByCode(request, [code])
    }
  })

  test('creates a role with permissions from the tree and echoes them on edit', async ({
    page,
    request,
  }) => {
    const suffix = randomSuffix()
    const name = `测试角色${suffix}`
    const code = `test_role_${suffix}`
    try {
      await openCreateRoleModal(page)
      await page.getByTestId('role-name-input').fill(name)
      await page.getByTestId('role-code-input').fill(code)

      // 勾选「查看用户」所在分组（用户管理）下的叶子
      await page.getByTestId('permission-system:user:read').click()
      await page.getByTestId('permission-system:user:create').click()
      await page.getByRole('button', { name: '保存' }).click()

      await expect(page.getByText('角色创建成功', { exact: true })).toBeVisible()
      await expect(page.getByRole('dialog')).not.toBeVisible()

      const row = page.getByRole('row').filter({ hasText: name })
      await expect(row).toBeVisible()
      await expect(row).toContainText(code)
      await expect(row).toContainText('等 2 项')

      // 重新打开编辑：权限树回显已勾选的权限，分组为半选态
      await row.getByTestId(`role-actions-${code}`).click()
      await page.getByRole('menuitem', { name: '编辑角色' }).click()
      await expect(page.getByRole('dialog')).toBeVisible()
      await expect(page.getByTestId('permission-system:user:read')).toHaveAttribute(
        'aria-checked',
        'true',
      )
      await expect(page.getByTestId('permission-system:user:create')).toHaveAttribute(
        'aria-checked',
        'true',
      )
      await expect(page.getByTestId('permission-system:user:delete')).toHaveAttribute(
        'aria-checked',
        'false',
      )
      await expect(
        page.getByRole('checkbox', { name: '用户管理', exact: true }),
      ).toHaveAttribute('aria-checked', 'mixed')
    } finally {
      await deleteRolesByCode(request, [code])
    }
  })

  test('group checkbox checks all leaves and shows indeterminate state', async ({
    page,
    request,
  }) => {
    const suffix = randomSuffix()
    const code = `test_role_group_${suffix}`
    try {
      await openCreateRoleModal(page)
      await page.getByTestId('role-name-input').fill(`分组角色${suffix}`)
      await page.getByTestId('role-code-input').fill(code)

      const options = await getPermissionOptions(page.request)
      const roleGroup = options.find((item) => item.menu_title === '角色管理')
      expect(roleGroup).toBeTruthy()

      // 勾选单个叶子后分组变为半选
      const firstLeaf = options.find((item) => item.menu_title === '角色管理')!
      await page.getByTestId(`permission-${firstLeaf.code}`).click()
      const groupCheckbox = page.getByRole('checkbox', { name: '角色管理', exact: true })
      await expect(groupCheckbox).toHaveAttribute('aria-checked', 'mixed')

      // 勾选分组后全部叶子被选中
      await groupCheckbox.click()
      const roleLeaves = options.filter((item) => item.menu_title === '角色管理')
      for (const leaf of roleLeaves) {
        await expect(page.getByTestId(`permission-${leaf.code}`)).toHaveAttribute(
          'aria-checked',
          'true',
        )
      }
      await expect(groupCheckbox).toHaveAttribute('aria-checked', 'true')

      // 再次点击分组取消全部
      await groupCheckbox.click()
      for (const leaf of roleLeaves) {
        await expect(page.getByTestId(`permission-${leaf.code}`)).toHaveAttribute(
          'aria-checked',
          'false',
        )
      }

      await page.getByRole('button', { name: '取消' }).click()
    } finally {
      await deleteRolesByCode(request, [code])
    }
  })

  test('edits and deletes a role', async ({ page, request }) => {
    const suffix = randomSuffix()
    const code = `test_role_edit_${suffix}`
    const name = `待编辑角色${suffix}`
    const updatedName = `已更新角色${suffix}`
    try {
      await openCreateRoleModal(page)
      await page.getByTestId('role-name-input').fill(name)
      await page.getByTestId('role-code-input').fill(code)
      await page.getByRole('button', { name: '保存' }).click()
      await expect(page.getByRole('dialog')).not.toBeVisible()

      const row = page.getByRole('row').filter({ hasText: name })
      await row.getByTestId(`role-actions-${code}`).click()
      await page.getByRole('menuitem', { name: '编辑角色' }).click()
      await page.getByTestId('role-name-input').fill(updatedName)
      await page.getByRole('button', { name: '保存' }).click()

      await expect(page.getByText('角色更新成功', { exact: true })).toBeVisible()
      await expect(page.getByRole('row').filter({ hasText: updatedName })).toBeVisible()

      const updatedRow = page.getByRole('row').filter({ hasText: updatedName })
      await updatedRow.getByTestId(`role-actions-${code}`).click()
      await page.getByRole('menuitem', { name: '删除角色' }).click()
      await page.getByRole('button', { name: '删除', exact: true }).click()

      await expect(page.getByText('角色删除成功', { exact: true })).toBeVisible()
      await expect(page.getByRole('row').filter({ hasText: updatedName })).not.toBeVisible()
    } finally {
      await deleteRolesByCode(request, [code])
    }
  })

  test('toggles a role status inline from the table', async ({
    page,
    request,
  }) => {
    const suffix = randomSuffix()
    const code = `test_role_toggle_${suffix}`
    try {
      await openCreateRoleModal(page)
      await page.getByTestId('role-name-input').fill(`状态切换角色${suffix}`)
      await page.getByTestId('role-code-input').fill(code)
      await page.getByRole('button', { name: '保存' }).click()
      await expect(page.getByRole('dialog')).not.toBeVisible()

      const toggle = page.getByTestId(`role-status-switch-${code}`)
      await expect(toggle).toHaveAttribute('aria-checked', 'true')
      await toggle.click()
      await expect(page.getByText('角色更新成功', { exact: true })).toBeVisible()
      await expect(toggle).toHaveAttribute('aria-checked', 'false')

      // 刷新后仍为禁用状态
      await page.reload()
      await expect(page.getByTestId(`role-status-switch-${code}`)).toHaveAttribute(
        'aria-checked',
        'false',
      )
    } finally {
      await deleteRolesByCode(request, [code])
    }
  })

  test('searches roles by keyword', async ({ page, request }) => {
    const suffix = randomSuffix()
    const code = `test_role_search_${suffix}`
    const name = `搜索角色${suffix}`
    try {
      await openCreateRoleModal(page)
      await page.getByTestId('role-name-input').fill(name)
      await page.getByTestId('role-code-input').fill(code)
      await page.getByRole('button', { name: '保存' }).click()
      await expect(page.getByRole('dialog')).not.toBeVisible()

      await page.getByTestId('role-search-input').fill(code)
      await page.getByTestId('role-search-button').click()
      await expect(page.getByRole('row').filter({ hasText: code })).toBeVisible()
      await expect(page.getByTestId('roles-total')).toContainText('共 1 条')
    } finally {
      await deleteRolesByCode(request, [code])
    }
  })

  test('disables save while the permission catalog is pending', async ({
    page,
  }) => {
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    await page.route('**/api/v1/permissions/options', async (route) => {
      await gate
      await route.continue()
    })
    try {
      await openCreateRoleModal(page)
      await expect(page.getByTestId('permission-tree')).toContainText('加载权限目录中')
      await expect(page.getByTestId('role-save-button')).toBeDisabled()
      release()
      await expect(page.getByTestId('role-save-button')).toBeEnabled()
    } finally {
      release()
      await page.unroute('**/api/v1/permissions/options')
    }
  })

  test('does not overwrite grants when the permission catalog fails to load', async ({
    page,
    request,
  }) => {
    const suffix = randomSuffix()
    const code = `test_role_catalog_${suffix}`
    try {
      // 先创建带权限的角色
      const headers = await getSuperuserHeaders(request)
      const options = await getPermissionOptions(request)
      const leaf = options.find((item) => item.code === 'system:user:read')!
      const create = await request.post('/api/v1/roles/', {
        headers,
        data: { name: `目录失败角色${suffix}`, code },
      })
      const role = (await create.json()) as { id: string }
      await request.put(`/api/v1/roles/${role.id}/permissions`, {
        headers,
        data: { permission_ids: [leaf.id] },
      })

      await page.route('**/api/v1/permissions/options', (route) =>
        route.fulfill({ status: 500, body: JSON.stringify({ detail: 'boom' }) }),
      )
      await page.reload()

      const row = page.getByRole('row').filter({ hasText: code })
      await row.getByTestId(`role-actions-${code}`).click()
      await page.getByRole('menuitem', { name: '编辑角色' }).click()

      await expect(page.getByTestId('permission-tree-error')).toBeVisible()
      await page.getByTestId('role-description-input').fill('updated without catalog')
      await page.getByRole('button', { name: '保存' }).click()
      await expect(page.getByText('角色更新成功', { exact: true })).toBeVisible()

      // 已有授权没有被清空：重新打开编辑（权限目录恢复正常）时回显原授权
      await page.unroute('**/api/v1/permissions/options')
      await row.getByTestId(`role-actions-${code}`).click()
      await page.getByRole('menuitem', { name: '编辑角色' }).click()
      await expect(page.getByTestId('permission-system:user:read')).toHaveAttribute(
        'aria-checked',
        'true',
      )
      await expect(page.getByTestId('permission-system:user:create')).toHaveAttribute(
        'aria-checked',
        'false',
      )
      await page.getByRole('button', { name: '取消' }).click()
    } finally {
      await page.unroute('**/api/v1/permissions/options')
      await deleteRolesByCode(request, [code])
    }
  })
})

test.describe('Role permissions enforcement', () => {
  test('disabling a role revokes access on the next request without re-login', async ({
    page,
    request,
    createdUsers,
  }) => {
    const suffix = randomSuffix()
    const roleCode = `test_role_disabled_${suffix}`
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)

    const headers = await getSuperuserHeaders(request)
    const options = await getPermissionOptions(request)
    const readPermission = options.find((item) => item.code === 'system:role:read')!
    const createRole = await request.post('/api/v1/roles/', {
      headers,
      data: { name: `禁用测试角色${suffix}`, code: roleCode },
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
      await page.goto('/system/roles')
      await expect(page).toHaveURL(/\/system\/roles\/?$/)
      await expect(page.getByRole('heading', { name: '角色管理' })).toBeVisible()
      // 只读角色看不到新增/批量删除按钮
      await expect(page.getByTestId('role-add-button')).toHaveCount(0)
      await expect(page.getByTestId('role-batch-delete-button')).toHaveCount(0)

      // 禁用角色后，无需重新登录，不刷新页面直接导航即失效
      const disable = await request.put(`/api/v1/roles/${role.id}`, {
        headers,
        data: { status: 'disabled' },
      })
      expect(disable.ok()).toBeTruthy()

      await page.getByRole('link', { name: '仪表盘', exact: true }).click()
      await expect(page).toHaveURL(/\/$/)
      // 侧边栏的角色管理入口随之消失
      await expect(
        page.getByRole('navigation', { name: '主导航' }).getByRole('link', {
          name: '角色管理',
          exact: true,
        }),
      ).toHaveCount(0)
      // 直接访问仍被拒绝
      await page.goto('/system/roles')
      await expect(page).toHaveURL(/\/$/)
    } finally {
      await deleteRolesByCode(request, [roleCode])
    }
  })

  test('revoking a permission takes effect on the next navigation without re-login', async ({
    page,
    request,
    createdUsers,
  }) => {
    const suffix = randomSuffix()
    const roleCode = `test_role_revoke_${suffix}`
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)

    const headers = await getSuperuserHeaders(request)
    const options = await getPermissionOptions(request)
    const readPermission = options.find((item) => item.code === 'system:role:read')!
    const createRole = await request.post('/api/v1/roles/', {
      headers,
      data: { name: `撤权测试角色${suffix}`, code: roleCode },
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
      await page.goto('/system/roles')
      await expect(page.getByRole('heading', { name: '角色管理' })).toBeVisible()

      // 整体替换为空，撤销权限后无需重新登录
      const revoke = await request.put(
        `/api/v1/roles/${role.id}/permissions`,
        { headers, data: { permission_ids: [] } },
      )
      expect(revoke.ok()).toBeTruthy()

      await page.getByRole('link', { name: '仪表盘', exact: true }).click()
      await expect(page).toHaveURL(/\/$/)
      await expect(
        page.getByRole('navigation', { name: '主导航' }).getByRole('link', {
          name: '角色管理',
          exact: true,
        }),
      ).toHaveCount(0)
    } finally {
      await deleteRolesByCode(request, [roleCode])
    }
  })
})
