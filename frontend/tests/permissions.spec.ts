import { expect, test, type Page, type Route } from '@playwright/test'
import {
  createPrivateUser,
  createTestPermission,
  createTestRole,
  deleteTestPermission,
  deleteTestRole,
  deleteTestUser,
  findPermissionByCode,
  grantRolePermissions,
  replaceUserRoles,
  superuserApi,
  uniqueSuffix,
} from './helpers/api'
import { expectToast, gotoPermissions, login, searchPermissions, setLocaleCookie } from './helpers/shell'

async function permissionRow(page: Page, code: string) {
  return page.getByRole('row').filter({ hasText: code })
}

function uiOnlyBadges(page: Page) {
  return page.locator('[data-testid="permissions-origin"][data-origin="custom"]')
}

async function cleanupPermission(
  api: Awaited<ReturnType<typeof superuserApi>>,
  code: string,
  id: string | null,
): Promise<void> {
  const resolvedId = id ?? (await findPermissionByCode(api, code))?.id ?? null
  if (resolvedId) await deleteTestPermission(api, resolvedId)
}

test.describe('权限目录', () => {
  test.beforeEach(async ({ page }) => {
    await gotoPermissions(page)
    await expect(page.getByTestId('permissions-table')).toBeVisible()
  })

  test('列表按菜单分组展示系统权限并标出来源', async ({ page }) => {
    await searchPermissions(page, 'system:user:')
    await expect(page.getByRole('row').filter({ hasText: 'system:user:' })).toHaveCount(4)

    // 系统权限默认归属对应菜单分组
    const group = page.getByTestId('permissions-group-label').filter({ hasText: '用户管理' })
    await expect(group).toBeVisible()
    const origin = page.getByRole('row').filter({ hasText: 'system:user:read' }).getByTestId('permissions-origin')
    await expect(origin).toHaveAttribute('data-origin', 'system')
  })

  test('按权限码搜索并显示空态', async ({ page }) => {
    await searchPermissions(page, 'system:user:read')
    await expect(await permissionRow(page, 'system:user:read')).toBeVisible()
    await expect(page.getByRole('row').filter({ hasText: 'system:user:update' })).toHaveCount(0)

    await searchPermissions(page, `missing_${uniqueSuffix()}`)
    await expect(page.getByTestId('permissions-empty')).toBeVisible()
  })

  test('分页与每页条数', async ({ page }) => {
    const api = await superuserApi()
    const prefix = `ui:page-${uniqueSuffix()}`
    const created: { id: string }[] = []
    try {
      for (let index = 0; index < 11; index++) {
        created.push(await createTestPermission(api, {
          code: `${prefix}-${String(index).padStart(2, '0')}:view`,
        }))
      }
      await searchPermissions(page, prefix)
      // 每组 1 项（未分组），分组行 + 叶子行同在一页
      await expect(uiOnlyBadges(page)).toHaveCount(10)

      await page.getByRole('button', { name: '下一页' }).click()
      await expect(page).toHaveURL(/page=2/)
      await expect(uiOnlyBadges(page)).toHaveCount(1)

      await page.getByTestId('permissions-page-size').click()
      await page.getByRole('option', { name: '每页 20 条' }).click()
      await expect(page).toHaveURL(/limit=20/)
      await expect(page).not.toHaveURL(/page=/)
      await expect(uiOnlyBadges(page)).toHaveCount(11)
    }
    finally {
      for (const permission of created) await deleteTestPermission(api, permission.id)
      await api.dispose()
    }
  })

  test('按列排序并同步 URL', async ({ page }) => {
    const api = await superuserApi()
    const prefix = `ui:sort-${uniqueSuffix()}`
    const created: { id: string, code: string }[] = []
    try {
      for (const suffix of ['b', 'c', 'a']) {
        created.push(await createTestPermission(api, { code: `${prefix}-${suffix}:view` }))
      }

      await searchPermissions(page, prefix)
      const rows = page.getByRole('row').filter({ hasText: prefix })
      await expect(rows).toHaveCount(3)
      // 默认按权限码升序
      await expect(rows.nth(0)).toContainText(`${prefix}-a:view`)
      await expect(rows.nth(2)).toContainText(`${prefix}-c:view`)

      const codeHeader = page.getByRole('columnheader', { name: '权限码' })
      await expect(codeHeader).toHaveAttribute('aria-sort', 'ascending')
      await codeHeader.getByRole('button').click()
      await expect(page).toHaveURL(/order_direction=desc/)
      // code 是默认排序字段，不出现在 URL 中
      await expect(page).not.toHaveURL(/order_by=/)
      await expect(codeHeader).toHaveAttribute('aria-sort', 'descending')
      await expect(rows.nth(0)).toContainText(`${prefix}-c:view`)
      await expect(rows.nth(2)).toContainText(`${prefix}-a:view`)

      const titleHeader = page.getByRole('columnheader', { name: '名称' })
      await titleHeader.getByRole('button').click()
      await expect(page).toHaveURL(/order_by=title/)
      await expect(titleHeader).toHaveAttribute('aria-sort', 'ascending')
    }
    finally {
      for (const permission of created) await deleteTestPermission(api, permission.id)
      await api.dispose()
    }
  })

  test('菜单分组加载失败时保留已选分组并可重试', async ({ page }) => {
    const api = await superuserApi()
    const marker = uniqueSuffix()
    const code = `ui:groupfail-${marker}:view`
    let createdId: string | null = null
    try {
      const permission = await createTestPermission(api, { code, title: '带分组的权限' })
      createdId = permission.id
      // 绑定到「用户管理」菜单
      const menus = await api.get('/api/v1/menus/options')
      const menuBody = await menus.json() as { id: string, code: string }[]
      const usersMenu = menuBody.find(menu => menu.code === 'system.users')
      expect(usersMenu).toBeTruthy()
      const bound = await api.put(`/api/v1/permissions/${permission.id}`, {
        data: { menu_id: usersMenu!.id },
      })
      expect(bound.ok()).toBeTruthy()

      let calls = 0
      await page.route('**/api/v1/menus/options', async (route) => {
        calls += 1
        if (calls === 1) {
          await route.abort()
          return
        }
        await route.continue()
      })

      await searchPermissions(page, code)
      const row = await permissionRow(page, code)
      await row.getByRole('button', { name: '编辑' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()
      await expect(dialog.getByTestId('permission-form-menu-group-error')).toBeVisible()
      // 已选分组仍回显为菜单标题，未被清空
      await expect(dialog.getByTestId('permission-form-menu-group')).toContainText('用户管理')

      await dialog.getByRole('button', { name: '重试' }).click()
      await expect(dialog.getByTestId('permission-form-menu-group-error')).toHaveCount(0)
      await expect(dialog.getByTestId('permission-form-menu-group')).toContainText('用户管理')
    }
    finally {
      await page.unroute('**/api/v1/menus/options')
      await cleanupPermission(api, code, createdId)
      await api.dispose()
    }
  })

  test('加载态可见', async ({ page }) => {
    let pending: Route | undefined
    await page.route('**/api/v1/permissions/**', (route) => {
      pending = route
    })
    try {
      await page.getByRole('button', { name: '刷新' }).click()
      await expect(page.getByTestId('permissions-table').locator('table')).toHaveAttribute('aria-busy', 'true')
      await pending?.continue()
      await expect(page.getByTestId('permissions-table').locator('table')).not.toHaveAttribute('aria-busy', 'true')
    }
    finally {
      await page.unroute('**/api/v1/permissions/**')
    }
  })

  test('新建 UI-only 权限并选择菜单分组', async ({ page }) => {
    const api = await superuserApi()
    const marker = uniqueSuffix()
    const code = `ui:report-${marker}:view`
    let createdId: string | null = null
    try {
      await page.getByRole('button', { name: '新增' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()
      await dialog.getByLabel('权限码').fill(code)
      await dialog.getByLabel('名称').fill('查看报表')
      await dialog.getByLabel('描述').fill('E2E 创建的 UI-only 权限')
      await dialog.getByTestId('permission-form-menu-group').click()
      await page.getByRole('option', { name: '用户管理' }).click()
      await page.keyboard.press('Escape')
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '权限已创建')
      await expect(dialog).toBeHidden()

      await searchPermissions(page, code)
      const row = await permissionRow(page, code)
      await expect(row).toBeVisible()
      const origin = row.getByTestId('permissions-origin')
      await expect(origin).toHaveAttribute('data-origin', 'custom')
      await expect(page.getByTestId('permissions-group-label').filter({ hasText: '用户管理' })).toBeVisible()

      const created = await findPermissionByCode(api, code)
      expect(created).not.toBeNull()
      createdId = created!.id
    }
    finally {
      await cleanupPermission(api, code, createdId)
      await api.dispose()
    }
  })

  test('新建未分组 UI-only 权限显示在未分组下', async ({ page }) => {
    const api = await superuserApi()
    const marker = uniqueSuffix()
    const code = `ui:ungrouped-${marker}:view`
    try {
      await page.getByRole('button', { name: '新增' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()
      await dialog.getByLabel('权限码').fill(code)
      await dialog.getByLabel('名称').fill('未分组权限')
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '权限已创建')
      await expect(dialog).toBeHidden()

      await searchPermissions(page, code)
      await expect(await permissionRow(page, code)).toBeVisible()
      await expect(page.getByTestId('permissions-group-label').filter({ hasText: '未分组' })).toBeVisible()
    }
    finally {
      await cleanupPermission(api, code, null)
      await api.dispose()
    }
  })

  test('系统权限可编辑展示属性但不可改名、不可删除', async ({ page }) => {
    const api = await superuserApi()
    let originalTitle = ''
    try {
      await searchPermissions(page, 'system:user:read')
      const row = await permissionRow(page, 'system:user:read')
      await expect(row).toBeVisible()
      // 系统权限没有删除按钮
      await expect(row.getByRole('button', { name: '删除' })).toHaveCount(0)

      const list = await api.get('/api/v1/permissions/', { params: { quick_search: 'system:user:read' } })
      const body = await list.json() as { data: { title: string }[] }
      originalTitle = body.data[0]?.title ?? ''

      await row.getByRole('button', { name: '编辑' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()
      // 权限码只读，不可改名
      await expect(dialog.getByLabel('权限码')).toBeDisabled()
      await dialog.getByLabel('名称').fill('查看用户（已改）')
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '权限已更新')
      await expect(dialog).toBeHidden()
      await expect(row).toContainText('查看用户（已改）')

      const updated = await api.get('/api/v1/permissions/', { params: { quick_search: 'system:user:read' } })
      const updatedBody = await updated.json() as { data: { code: string, title: string }[] }
      expect(updatedBody.data[0]?.code).toBe('system:user:read')
      expect(updatedBody.data[0]?.title).toBe('查看用户（已改）')
    }
    finally {
      if (originalTitle) {
        const list = await api.get('/api/v1/permissions/', { params: { quick_search: 'system:user:read' } })
        const body = await list.json() as { data: { id: string }[] }
        const id = body.data[0]?.id
        if (id) {
          await api.put(`/api/v1/permissions/${id}`, { data: { title: originalTitle } })
        }
      }
      await api.dispose()
    }
  })

  test('系统权限不提供删除入口，后端也拒绝删除', async ({ page }) => {
    const api = await superuserApi()
    try {
      await searchPermissions(page, 'system:user:read')
      const row = await permissionRow(page, 'system:user:read')
      await expect(row.getByRole('button', { name: '删除' })).toHaveCount(0)

      const list = await api.get('/api/v1/permissions/', { params: { quick_search: 'system:user:read' } })
      const body = await list.json() as { data: { id: string }[] }
      const id = body.data[0]!.id
      const denied = await api.delete(`/api/v1/permissions/${id}`)
      expect(denied.status()).toBe(400)
      expect((await denied.json() as { detail: string }).detail).toBe('System permissions cannot be deleted')
    }
    finally {
      await api.dispose()
    }
  })

  test('UI-only 权限可编辑并删除', async ({ page }) => {
    const api = await superuserApi()
    const marker = uniqueSuffix()
    const code = `ui:deletable-${marker}:view`
    let createdId: string | null = null
    try {
      const permission = await createTestPermission(api, { code, title: '待删除权限' })
      createdId = permission.id

      await searchPermissions(page, code)
      const row = await permissionRow(page, code)
      await expect(row).toBeVisible()
      await row.getByRole('button', { name: '编辑' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()
      await expect(dialog.getByLabel('权限码')).toBeDisabled()
      await dialog.getByLabel('名称').fill('已重命名权限')
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '权限已更新')
      await expect(dialog).toBeHidden()
      await expect(row).toContainText('已重命名权限')

      await row.getByRole('button', { name: '删除' }).click()
      const confirm = page.getByRole('dialog')
      await expect(confirm).toContainText(code)
      await confirm.getByRole('button', { name: '删除' }).click()
      await expectToast(page, '权限已删除')
      await expect(confirm).toBeHidden()
      await expect(page.getByTestId('permissions-empty')).toBeVisible()

      expect(await findPermissionByCode(api, code)).toBeNull()
    }
    finally {
      if (createdId) await deleteTestPermission(api, createdId)
      await api.dispose()
    }
  })

  test('分组可折叠与展开', async ({ page }) => {
    await searchPermissions(page, 'system:user:')
    const rows = page.getByRole('row').filter({ hasText: 'system:user:' })
    await expect(rows).toHaveCount(4)

    const toggle = page.getByTestId('permissions-group-label').filter({ hasText: '用户管理' })
      .locator('..')
      .getByRole('button', { name: /折叠分组|展开分组/ })
    await toggle.click()
    await expect(rows).toHaveCount(0)
    await toggle.click()
    await expect(rows).toHaveCount(4)
  })

  test('未授权用户看不到新增、编辑、删除按钮', async ({ browser }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    const user = await createPrivateUser()
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await grantRolePermissions(api, role.id, ['system:permission:read'])
      await replaceUserRoles(api, user.id, [role.id])

      await login(page, user.email, user.password)
      await gotoPermissions(page)

      await expect(page.getByTestId('permissions-table')).toBeVisible()
      await expect(page.getByRole('button', { name: '新增' })).toHaveCount(0)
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

  test('未登录访问权限页跳转登录页', async ({ browser }) => {
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await setLocaleCookie(page)
      await page.goto('/system/permissions')
      await expect.poll(() => new URL(page.url()).pathname).toBe('/login')
      expect(new URL(page.url()).searchParams.get('redirect')).toBe('/system/permissions')
    }
    finally {
      await context.close()
    }
  })
})
