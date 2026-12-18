import { expect, test, type Page } from '@playwright/test'
import {
  FIRST_SUPERUSER,
  createPrivateUser,
  createTestRole,
  createTestUser,
  deleteTestRole,
  deleteTestUser,
  grantRolePermissions,
  replaceUserRoles,
  superuserApi,
  uniqueSuffix,
} from './helpers/api'
import { expectToast, gotoUsers, login } from './helpers/shell'

async function searchFor(page: Page, keyword: string): Promise<void> {
  const search = page.getByRole('textbox', { name: '搜索' })
  await search.fill(keyword)
  await expect.poll(() => {
    const url = new URL(page.url())
    return url.searchParams.get('quick_search')
  }).toBe(keyword)
}

async function userRow(page: Page, email: string) {
  return page.getByRole('row').filter({ hasText: email })
}

test.describe('用户管理', () => {
  test.beforeEach(async ({ page }) => {
    await gotoUsers(page)
    await expect(page.getByTestId('users-table')).toBeVisible()
  })

  test('列表展示用户与角色标签', async ({ page }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    let user: { id: string, email: string } | null = null
    try {
      user = await createTestUser(api)
      await replaceUserRoles(api, user.id, [role.id])

      await searchFor(page, user.email)
      const row = await userRow(page, user.email)
      await expect(row).toBeVisible()
      await expect(row.getByText(role.name)).toBeVisible()
    }
    finally {
      if (user) await deleteTestUser(api, user.id)
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('按邮箱与姓名搜索', async ({ page }) => {
    const api = await superuserApi()
    const marker = uniqueSuffix()
    let user: { id: string, email: string } | null = null
    try {
      user = await createTestUser(api, {
        email: `search_${marker}@example.com`,
        full_name: `Searchable ${marker}`,
      })

      await searchFor(page, `search_${marker}`)
      await expect(await userRow(page, user.email)).toBeVisible()

      await searchFor(page, `Searchable ${marker}`)
      await expect(await userRow(page, user.email)).toBeVisible()
    }
    finally {
      if (user) await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('按列排序并同步 URL', async ({ page }) => {
    const api = await superuserApi()
    const prefix = `sort_${uniqueSuffix()}`
    const created: { id: string, email: string }[] = []
    try {
      for (const suffix of ['b', 'c', 'a']) {
        created.push(await createTestUser(api, { email: `${prefix}_${suffix}@example.com` }))
      }

      await searchFor(page, prefix)
      const emailHeader = page.getByRole('columnheader', { name: '邮箱' })
      await emailHeader.getByRole('button').click()
      await expect(page).toHaveURL(/order_by=email/)
      await expect(page).toHaveURL(/order_direction=asc/)
      await expect(emailHeader).toHaveAttribute('aria-sort', 'ascending')

      const rows = page.getByRole('row').filter({ hasText: prefix })
      await expect(rows).toHaveCount(3)
      await expect(rows.nth(0)).toContainText(`${prefix}_a@example.com`)
      await expect(rows.nth(2)).toContainText(`${prefix}_c@example.com`)

      await emailHeader.getByRole('button').click()
      await expect(emailHeader).toHaveAttribute('aria-sort', 'descending')
      // desc 是默认方向，按约定不出现在 URL 中
      await expect(page).not.toHaveURL(/order_direction/)
      await expect(rows.nth(0)).toContainText(`${prefix}_c@example.com`)
    }
    finally {
      for (const user of created) await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('分页与每页条数', async ({ page }) => {
    const api = await superuserApi()
    const prefix = `page_${uniqueSuffix()}`
    const created: { id: string, email: string }[] = []
    try {
      for (let index = 0; index < 11; index++) {
        created.push(await createTestUser(api, {
          email: `${prefix}_${String(index).padStart(2, '0')}@example.com`,
        }))
      }
      await searchFor(page, prefix)
      await expect(page.getByRole('row').filter({ hasText: prefix })).toHaveCount(10)

      await page.getByRole('button', { name: '下一页' }).click()
      await expect(page).toHaveURL(/page=2/)
      await expect(page.getByRole('row').filter({ hasText: prefix })).toHaveCount(1)

      // 每页条数变化回到第 1 页并写入 URL
      await page.getByTestId('users-page-size').click()
      await page.getByRole('option', { name: '每页 20 条' }).click()
      await expect(page).toHaveURL(/limit=20/)
      await expect(page).not.toHaveURL(/page=/)
      await expect(page.getByRole('row').filter({ hasText: prefix })).toHaveCount(11)
    }
    finally {
      for (const user of created) await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('新增用户并分配角色', async ({ page }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    const marker = uniqueSuffix()
    const email = `created_${marker}@example.com`
    let createdId: string | null = null
    try {
      await page.getByRole('button', { name: '新增' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()
      await dialog.getByLabel('邮箱').fill(email)
      await dialog.getByLabel('密码').fill('password123')
      await dialog.getByLabel('姓名').fill('Created User')
      await dialog.getByTestId('user-form-roles').click()
      await page.getByRole('option', { name: role.name }).click()
      await page.keyboard.press('Escape')
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '用户已创建')
      await expect(dialog).toBeHidden()

      await searchFor(page, email)
      const row = await userRow(page, email)
      await expect(row).toBeVisible()
      await expect(row.getByText(role.name)).toBeVisible()
      await expect(row.getByText('Created User')).toBeVisible()

      const list = await api.get('/api/v1/users/', { params: { quick_search: email } })
      const body = await list.json() as { data: { id: string }[] }
      createdId = body.data[0]?.id ?? null
    }
    finally {
      if (createdId) await deleteTestUser(api, createdId)
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('编辑用户资料与角色回显、可多选与清空', async ({ page }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    const secondRole = await createTestRole(api)
    const initial = await createTestUser(api)
    try {
      await replaceUserRoles(api, initial.id, [role.id])

      await searchFor(page, initial.email)
      const row = await userRow(page, initial.email)
      await row.getByRole('button', { name: '编辑' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()

      // 已有角色回显为名称而非 UUID
      await expect(dialog.getByTestId('user-form-roles')).toContainText(role.name)

      await dialog.getByLabel('姓名').fill('Renamed User')
      await dialog.getByTestId('user-form-roles').click()
      await page.getByRole('option', { name: secondRole.name }).click()
      await page.keyboard.press('Escape')
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '用户已更新')
      await expect(dialog).toBeHidden()

      await expect(row).toContainText('Renamed User')
      await expect(row.getByText(role.name)).toBeVisible()
      await expect(row.getByText(secondRole.name)).toBeVisible()

      // 再次打开，取消已选角色（清空）
      await row.getByRole('button', { name: '编辑' }).click()
      await expect(dialog).toBeVisible()
      await dialog.getByTestId('user-form-roles').click()
      await page.getByRole('option', { name: role.name }).click()
      await page.getByRole('option', { name: secondRole.name }).click()
      await page.keyboard.press('Escape')
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '用户已更新')
      await expect(dialog).toBeHidden()
      await expect(row.getByText(role.name)).toHaveCount(0)
      await expect(row.getByText(secondRole.name)).toHaveCount(0)
      // 清空后仍保留用户本身
      await expect(row).toBeVisible()
    }
    finally {
      await deleteTestUser(api, initial.id)
      await deleteTestRole(api, role.id)
      await deleteTestRole(api, secondRole.id)
      await api.dispose()
    }
  })

  test('单行删除带确认并刷新列表', async ({ page }) => {
    const api = await superuserApi()
    const user = await createTestUser(api)
    try {
      await searchFor(page, user.email)
      const row = await userRow(page, user.email)
      await row.getByRole('button', { name: '删除' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toContainText(user.email)
      await dialog.getByRole('button', { name: '删除' }).click()
      await expectToast(page, '用户已删除')
      await expect(dialog).toBeHidden()
      await expect(page.getByRole('row').filter({ hasText: user.email })).toHaveCount(0)

      const read = await api.get(`/api/v1/users/${user.id}`)
      expect(read.status()).toBe(404)
    }
    finally {
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('批量删除已选用户并确认', async ({ page }) => {
    const api = await superuserApi()
    const prefix = `batch_${uniqueSuffix()}`
    const created: { id: string, email: string }[] = []
    try {
      for (const suffix of ['a', 'b']) {
        created.push(await createTestUser(api, { email: `${prefix}_${suffix}@example.com` }))
      }
      await searchFor(page, prefix)
      await expect(page.getByRole('row').filter({ hasText: prefix })).toHaveCount(2)

      for (const user of created) {
        await userRow(page, user.email).then(row => row.getByRole('checkbox').check())
      }
      await page.getByRole('button', { name: /批量删除/ }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toContainText('2')
      await dialog.getByRole('button', { name: '删除' }).click()
      await expectToast(page, '用户已删除')
      await expect(page.getByRole('row').filter({ hasText: prefix })).toHaveCount(0)

      for (const user of created) {
        const read = await api.get(`/api/v1/users/${user.id}`)
        expect(read.status()).toBe(404)
      }
    }
    finally {
      for (const user of created) await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('行内切换启用状态', async ({ page }) => {
    const api = await superuserApi()
    const user = await createTestUser(api)
    try {
      await searchFor(page, user.email)
      const row = await userRow(page, user.email)
      const toggle = row.getByRole('switch', { name: '切换启用状态' })
      await expect(toggle).toHaveAttribute('aria-checked', 'true')
      await toggle.click()
      await expect(toggle).toHaveAttribute('aria-checked', 'false')

      const read = await api.get(`/api/v1/users/${user.id}`)
      const body = await read.json() as { is_active: boolean }
      expect(body.is_active).toBe(false)

      await toggle.click()
      await expect(toggle).toHaveAttribute('aria-checked', 'true')
    }
    finally {
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('列显隐菜单可隐藏列', async ({ page }) => {
    await expect(page.getByRole('columnheader', { name: '姓名' })).toBeVisible()
    await page.getByRole('button', { name: '列显示' }).click()
    await page.getByRole('menuitemcheckbox', { name: '姓名' }).click()
    await expect(page.getByRole('columnheader', { name: '姓名' })).toBeHidden()
  })

  test('当前用户行不显示删除按钮', async ({ page }) => {
    await searchFor(page, FIRST_SUPERUSER)
    const row = await userRow(page, FIRST_SUPERUSER)
    await expect(row.getByRole('button', { name: '编辑' })).toBeVisible()
    await expect(row.getByRole('button', { name: '删除' })).toHaveCount(0)
  })

  test('未登录访问跳转登录页，登录后进入用户管理', async ({ browser }) => {
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    await page.goto('/system/users')
    await expect.poll(() => new URL(page.url()).pathname).toBe('/login')
    expect(new URL(page.url()).searchParams.get('redirect')).toBe('/system/users')
    await login(page)
    await expect(page).toHaveURL(/\/system\/users/)
    await expect(page.getByTestId('users-table')).toBeVisible()
    await context.close()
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
      await grantRolePermissions(api, role.id, ['system:user:read'])
      await replaceUserRoles(api, user.id, [role.id])

      await login(page, user.email, user.password)
      await gotoUsers(page)

      await expect(page.getByTestId('users-table')).toBeVisible()
      await expect(page.getByRole('button', { name: '新增' })).toHaveCount(0)
      // 勾选一行后仍不出现批量删除
      await page.getByRole('row').filter({ hasText: user.email }).getByRole('checkbox').check()
      await expect(page.getByRole('button', { name: /批量删除/ })).toHaveCount(0)
      await expect(page.getByRole('button', { name: '编辑' })).toHaveCount(0)
      await expect(page.getByRole('button', { name: '删除' })).toHaveCount(0)
      await expect(page.getByRole('switch')).toHaveCount(0)
    }
    finally {
      await context.close()
      await deleteTestUser(api, user.id)
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })
})
