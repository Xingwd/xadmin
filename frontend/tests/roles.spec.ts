import { expect, test, request as playwrightRequest, type Page } from '@playwright/test'
import {
  createPrivateUser,
  createTestRole,
  createTestUser,
  deleteTestRole,
  deleteTestUser,
  grantRolePermissions,
  superuserApi,
  uniqueSuffix,
} from './helpers/api'
import { expectToast, gotoRoles, login, setLocaleCookie } from './helpers/shell'

async function searchFor(page: Page, keyword: string): Promise<void> {
  const search = page.getByRole('textbox', { name: '搜索' })
  await search.fill(keyword)
  await expect.poll(() => {
    const url = new URL(page.url())
    return url.searchParams.get('quick_search')
  }).toBe(keyword)
}

async function roleRow(page: Page, name: string) {
  return page.getByRole('row').filter({ hasText: name })
}

async function rolePermissions(api: Awaited<ReturnType<typeof superuserApi>>, roleId: string) {
  const response = await api.get(`/api/v1/roles/${roleId}`)
  expect(response.ok()).toBeTruthy()
  const body = await response.json() as { permissions?: { code: string }[] }
  return (body.permissions ?? []).map(permission => permission.code).sort()
}

async function findRoleByName(api: Awaited<ReturnType<typeof superuserApi>>, name: string) {
  const response = await api.get('/api/v1/roles/', { params: { quick_search: name, limit: 50 } })
  expect(response.ok()).toBeTruthy()
  const body = await response.json() as { data: { id: string, name: string }[] }
  return body.data.find(role => role.name === name) ?? null
}

test.describe('角色管理', () => {
  test.beforeEach(async ({ page }) => {
    await gotoRoles(page)
    await expect(page.getByTestId('roles-table')).toBeVisible()
  })

  test('列表展示角色与权限数量', async ({ page }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    try {
      await grantRolePermissions(api, role.id, ['system:user:read', 'system:role:read'])

      await searchFor(page, role.name)
      const row = await roleRow(page, role.name)
      await expect(row).toBeVisible()
      await expect(row).toContainText(role.code)
      await expect(row).toContainText('2 项权限')
    }
    finally {
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('按名称与标识搜索并显示空态', async ({ page }) => {
    const api = await superuserApi()
    const marker = uniqueSuffix()
    const role = await createTestRole(api, marker)
    try {
      await searchFor(page, `E2E Role ${marker}`)
      await expect(await roleRow(page, role.name)).toBeVisible()

      await searchFor(page, role.code)
      await expect(await roleRow(page, role.name)).toBeVisible()

      await searchFor(page, `missing_${marker}`)
      await expect(page.getByRole('row').filter({ hasText: `missing_${marker}` })).toHaveCount(0)
      await expect(page.getByTestId('roles-table')).toContainText('暂无数据')
    }
    finally {
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('分页与每页条数', async ({ page }) => {
    const api = await superuserApi()
    const prefix = `page_${uniqueSuffix()}`
    const created: { id: string }[] = []
    try {
      for (let index = 0; index < 11; index++) {
        const response = await api.post('/api/v1/roles/', {
          data: {
            name: `${prefix}_${String(index).padStart(2, '0')}`,
            code: `${prefix}_${String(index).padStart(2, '0')}`,
          },
        })
        expect(response.ok()).toBeTruthy()
        created.push(await response.json() as { id: string })
      }
      await searchFor(page, prefix)
      await expect(page.getByRole('row').filter({ hasText: prefix })).toHaveCount(10)

      await page.getByRole('button', { name: '下一页' }).click()
      await expect(page).toHaveURL(/page=2/)
      await expect(page.getByRole('row').filter({ hasText: prefix })).toHaveCount(1)

      await page.getByTestId('roles-page-size').click()
      await page.getByRole('option', { name: '每页 20 条' }).click()
      await expect(page).toHaveURL(/limit=20/)
      await expect(page).not.toHaveURL(/page=/)
      await expect(page.getByRole('row').filter({ hasText: prefix })).toHaveCount(11)
    }
    finally {
      for (const role of created) await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('新增角色并通过权限树勾选整组保存', async ({ page }) => {
    const api = await superuserApi()
    const marker = uniqueSuffix()
    const name = `CreatedRole_${marker}`
    const code = `created_role_${marker}`
    let createdId: string | null = null
    try {
      await page.getByRole('button', { name: '新增' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()
      await dialog.getByLabel('角色名称').fill(name)
      await dialog.getByLabel('角色标识').fill(code)
      await dialog.getByLabel('描述').fill('E2E 创建的角色')

      const groupCheckbox = dialog.getByRole('checkbox', { name: '用户管理' })
      await expect(groupCheckbox).toHaveAttribute('aria-checked', 'false')
      await groupCheckbox.click()
      // 勾选父节点连带全部后代
      for (const title of ['查看用户', '新增用户', '编辑用户', '删除用户']) {
        await expect(dialog.getByRole('checkbox', { name: title })).toHaveAttribute('aria-checked', 'true')
      }
      await expect(groupCheckbox).toHaveAttribute('aria-checked', 'true')

      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '角色已创建')
      await expect(dialog).toBeHidden()

      await searchFor(page, name)
      const row = await roleRow(page, name)
      await expect(row).toBeVisible()
      await expect(row).toContainText('4 项权限')

      const role = await findRoleByName(api, name)
      expect(role).not.toBeNull()
      createdId = role!.id
      // 组节点不进入提交载荷：落库的是 4 条权限码
      expect(await rolePermissions(api, createdId)).toEqual([
        'system:user:create',
        'system:user:delete',
        'system:user:read',
        'system:user:update',
      ])
    }
    finally {
      if (createdId) await deleteTestRole(api, createdId)
      await api.dispose()
    }
  })

  test('编辑角色回显权限树，支持半选态与整体替换', async ({ page }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    try {
      await grantRolePermissions(api, role.id, ['system:user:read', 'system:user:update'])

      await searchFor(page, role.name)
      const row = await roleRow(page, role.name)
      await row.getByRole('button', { name: '编辑' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()

      // 回显：部分勾选时父节点为半选
      const groupCheckbox = dialog.getByRole('checkbox', { name: '用户管理' })
      await expect(groupCheckbox).toHaveAttribute('aria-checked', 'mixed')
      await expect(dialog.getByRole('checkbox', { name: '查看用户' })).toHaveAttribute('aria-checked', 'true')
      await expect(dialog.getByRole('checkbox', { name: '编辑用户' })).toHaveAttribute('aria-checked', 'true')
      await expect(dialog.getByRole('checkbox', { name: '新增用户' })).toHaveAttribute('aria-checked', 'false')

      // 再勾选一个子项：半选变仍为半选；再勾选一个子项后全部子项选中 → 父节点置为勾选
      await dialog.getByRole('checkbox', { name: '新增用户' }).click()
      await expect(dialog.getByRole('checkbox', { name: '新增用户' })).toHaveAttribute('aria-checked', 'true')
      await expect(groupCheckbox).toHaveAttribute('aria-checked', 'mixed')
      await dialog.getByRole('checkbox', { name: '删除用户' }).click()
      await expect(groupCheckbox).toHaveAttribute('aria-checked', 'true')

      // 取消父节点：连带取消全部后代；重新勾选整组后取消「删除用户」→ 半选
      await groupCheckbox.click()
      for (const title of ['查看用户', '新增用户', '编辑用户', '删除用户']) {
        await expect(dialog.getByRole('checkbox', { name: title })).toHaveAttribute('aria-checked', 'false')
      }
      await groupCheckbox.click()
      await dialog.getByRole('checkbox', { name: '删除用户' }).click()
      await expect(groupCheckbox).toHaveAttribute('aria-checked', 'mixed')

      await dialog.getByLabel('描述').fill('已编辑')
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '角色已更新')
      await expect(dialog).toBeHidden()

      // 整体替换：只剩未取消的三项
      expect(await rolePermissions(api, role.id)).toEqual([
        'system:user:create',
        'system:user:read',
        'system:user:update',
      ])
    }
    finally {
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('清空全部权限后保存为空集合', async ({ page }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    try {
      await grantRolePermissions(api, role.id, ['system:role:read', 'system:role:update'])

      await searchFor(page, role.name)
      const row = await roleRow(page, role.name)
      await row.getByRole('button', { name: '编辑' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()

      const groupCheckbox = dialog.getByRole('checkbox', { name: '角色管理' })
      await expect(groupCheckbox).toHaveAttribute('aria-checked', 'mixed')
      // 半选组点击先勾全后代，再点一次取消整组
      await groupCheckbox.click()
      await expect(groupCheckbox).toHaveAttribute('aria-checked', 'true')
      await groupCheckbox.click()
      await expect(groupCheckbox).toHaveAttribute('aria-checked', 'false')

      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '角色已更新')
      await expect(dialog).toBeHidden()
      expect(await rolePermissions(api, role.id)).toEqual([])
    }
    finally {
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('单行删除带确认并刷新列表', async ({ page }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    try {
      await searchFor(page, role.name)
      const row = await roleRow(page, role.name)
      await row.getByRole('button', { name: '删除' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toContainText(role.name)
      await dialog.getByRole('button', { name: '删除' }).click()
      await expectToast(page, '角色已删除')
      await expect(dialog).toBeHidden()
      await expect(page.getByRole('row').filter({ hasText: role.name })).toHaveCount(0)

      const read = await api.get(`/api/v1/roles/${role.id}`)
      expect(read.status()).toBe(404)
    }
    finally {
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('批量删除已选角色并确认', async ({ page }) => {
    const api = await superuserApi()
    const prefix = `batch_${uniqueSuffix()}`
    const created: { id: string, name: string }[] = []
    try {
      for (const suffix of ['a', 'b']) {
        const response = await api.post('/api/v1/roles/', {
          data: { name: `${prefix}_${suffix}`, code: `${prefix}_${suffix}` },
        })
        expect(response.ok()).toBeTruthy()
        created.push(await response.json() as { id: string, name: string })
      }
      await searchFor(page, prefix)
      await expect(page.getByRole('row').filter({ hasText: prefix })).toHaveCount(2)

      for (const role of created) {
        await (await roleRow(page, role.name)).getByRole('checkbox').check()
      }
      await page.getByRole('button', { name: /批量删除/ }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toContainText('2')
      await dialog.getByRole('button', { name: '删除' }).click()
      await expectToast(page, '角色已删除')
      await expect(page.getByRole('row').filter({ hasText: prefix })).toHaveCount(0)

      for (const role of created) {
        const read = await api.get(`/api/v1/roles/${role.id}`)
        expect(read.status()).toBe(404)
      }
    }
    finally {
      for (const role of created) await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('权限目录加载失败时不清空已选权限，保存跳过权限替换', async ({ page }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    try {
      await grantRolePermissions(api, role.id, ['system:user:read', 'system:user:update'])

      await page.route('**/api/v1/permissions/options', route => route.abort())
      await searchFor(page, role.name)
      const row = await roleRow(page, role.name)
      await row.getByRole('button', { name: '编辑' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()

      await expect(dialog.getByTestId('role-form-permissions-error')).toBeVisible()
      await expect(dialog.getByRole('tree')).toHaveCount(0)

      await dialog.getByLabel('描述').fill('目录挂了也要能保存属性')
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, /权限未变更/)
      await expect(dialog).toBeHidden()

      // 角色属性已保存，已有授权未被清空
      const read = await api.get(`/api/v1/roles/${role.id}`)
      const body = await read.json() as { description: string | null }
      expect(body.description).toBe('目录挂了也要能保存属性')
      expect(await rolePermissions(api, role.id)).toEqual(['system:user:read', 'system:user:update'])
    }
    finally {
      await page.unroute('**/api/v1/permissions/options')
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('权限保存后对持有该角色的用户立即生效，无需重新登录', async ({ browser }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    const user = await createPrivateUser()
    const userContext = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const userPage = await userContext.newPage()
    const adminContext = await browser.newContext({
      locale: 'zh-CN',
      storageState: 'playwright/.auth/user.json',
    })
    const adminPage = await adminContext.newPage()
    try {
      // 用户先登录，此时角色没有任何权限
      const response = await api.put(`/api/v1/users/${user.id}/roles`, {
        data: { role_ids: [role.id] },
      })
      expect(response.ok()).toBeTruthy()

      await login(userPage, user.email, user.password)
      await expect(userPage.locator('body')).toContainText('主页')
      await expect(userPage.locator('body')).not.toContainText('系统管理')

      // 管理员在角色页为角色勾选「用户管理」读取权限
      await setLocaleCookie(adminPage)
      await adminPage.goto('/system/roles')
      await expect(adminPage.getByTestId('roles-table')).toBeVisible()
      const search = adminPage.getByRole('textbox', { name: '搜索' })
      await search.fill(role.name)
      await expect.poll(() => new URL(adminPage.url()).searchParams.get('quick_search')).toBe(role.name)
      const row = await roleRow(adminPage, role.name)
      await row.getByRole('button', { name: '编辑' }).click()
      const dialog = adminPage.getByRole('dialog')
      await expect(dialog).toBeVisible()
      await dialog.getByRole('checkbox', { name: '用户管理' }).click()
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(adminPage, '角色已更新')
      await expect(dialog).toBeHidden()
      expect(await rolePermissions(api, role.id)).toContain('system:user:read')

      // 用户未重新登录，刷新页面即可获得新菜单；接口即时放行
      await setLocaleCookie(userPage)
      await userPage.reload()
      await expect(userPage.locator('body')).toContainText('系统管理')
      await userPage.goto('/system/users')
      await expect(userPage.getByTestId('users-table')).toBeVisible()
      const token = await userPage.evaluate(() => {
        const match = document.cookie.split(';').map(part => part.trim()).find(part => part.startsWith('access_token='))
        return match ? decodeURIComponent(match.slice('access_token='.length)) : ''
      })
      expect(token).not.toBe('')
      const userApi = await playwrightRequest.newContext({
        baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:8000',
        extraHTTPHeaders: { Authorization: `Bearer ${token}` },
      })
      try {
        const allowed = await userApi.get('/api/v1/users/')
        expect(allowed.status()).toBe(200)

        // 管理员取消该权限并保存
        await row.getByRole('button', { name: '编辑' }).click()
        await expect(dialog).toBeVisible()
        await dialog.getByRole('checkbox', { name: '用户管理' }).click()
        await dialog.getByRole('button', { name: '保存' }).click()
        await expectToast(adminPage, '角色已更新')
        await expect(dialog).toBeHidden()
        expect(await rolePermissions(api, role.id)).toEqual([])

        // 同一令牌立即失去接口权限，刷新后菜单也随之消失
        const denied = await userApi.get('/api/v1/users/')
        expect(denied.status()).toBe(403)
      }
      finally {
        await userApi.dispose()
      }
      await userPage.reload()
      await expect(userPage.locator('body')).not.toContainText('系统管理')
      await expect(userPage.locator('body')).toContainText('主页')
    }
    finally {
      await userContext.close()
      await adminContext.close()
      await deleteTestUser(api, user.id)
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('只有读权限的用户看不到新增、批量删除与行内编辑删除', async ({ browser }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    const user = await createPrivateUser()
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await grantRolePermissions(api, role.id, ['system:role:read'])
      const assign = await api.put(`/api/v1/users/${user.id}/roles`, {
        data: { role_ids: [role.id] },
      })
      expect(assign.ok()).toBeTruthy()

      await login(page, user.email, user.password)
      await gotoRoles(page)

      await expect(page.getByTestId('roles-table')).toBeVisible()
      await expect(page.getByRole('button', { name: '新增' })).toHaveCount(0)
      await page.getByRole('row').filter({ hasText: role.name }).getByRole('checkbox').check()
      await expect(page.getByRole('button', { name: /批量删除/ })).toHaveCount(0)
      await expect(page.getByRole('button', { name: '编辑' })).toHaveCount(0)
      await expect(page.getByRole('button', { name: '删除' })).toHaveCount(0)
    }
    finally {
      await context.close()
      await deleteTestUser(api, user.id)
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })
})

test.describe('角色管理（访问与列表补充）', () => {
  test.beforeEach(async ({ page }) => {
    await gotoRoles(page)
  })

  test('未登录访问角色页跳转登录页', async ({ browser }) => {
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await page.goto('/system/roles')
      await expect.poll(() => new URL(page.url()).pathname).toBe('/login')
      expect(new URL(page.url()).searchParams.get('redirect')).toBe('/system/roles')
    }
    finally {
      await context.close()
    }
  })

  test('创建角色后角色列表仍能看到用户分配', async ({ page }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    const user = await createTestUser(api)
    try {
      const assign = await api.put(`/api/v1/users/${user.id}/roles`, {
        data: { role_ids: [role.id] },
      })
      expect(assign.ok()).toBeTruthy()
      await searchFor(page, role.name)
      const row = await roleRow(page, role.name)
      await expect(row).toContainText('1 个用户')
    }
    finally {
      await deleteTestUser(api, user.id)
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })
})
