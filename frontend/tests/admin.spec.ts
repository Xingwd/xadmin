import { expect, test } from './fixtures'
import { firstSuperuser, firstSuperuserPassword } from './config'
import { randomEmail, randomPassword } from './utils/random'
import { createUser, logInUser } from './utils/user'

test.use({ storageState: { cookies: [], origins: [] } })

test.describe('Admin page (superuser)', () => {
  test.beforeEach(async ({ page }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)
    await page.goto('/system/users')
  })

  test('is accessible and shows the heading and Add User button', async ({
    page,
  }) => {
    await expect(page.getByRole('heading', { name: '用户管理', exact: true })).toBeVisible()
    await expect(page.getByText('管理用户账号与权限')).toBeVisible()
    await expect(page.getByRole('button', { name: '新增用户' })).toBeVisible()
  })

  test('lists the seeded superuser with current-user marker', async ({
    page,
  }) => {
    const row = page.getByRole('row').filter({ hasText: firstSuperuser })
    await expect(row).toBeVisible()
    await expect(row.getByText('你')).toBeVisible()
    await expect(row.getByText('超级管理员')).toBeVisible()
    await expect(row.getByText('启用')).toBeVisible()
  })

  test('creates a new active user', async ({ page, createdUsers }) => {
    const email = randomEmail()
    const password = randomPassword()
    const fullName = 'Test User Admin'
    createdUsers.push(email)

    await page.getByRole('button', { name: '新增用户' }).click()
    await page.getByPlaceholder('邮箱').fill(email)
    await page.getByPlaceholder('姓名').fill(fullName)
    await page.getByPlaceholder('设置密码').first().fill(password)
    await page.getByPlaceholder('设置密码').last().fill(password)
    await page.getByLabel('启用账号').check()
    await page.getByRole('button', { name: '保存' }).click()

    await expect(page.getByText('用户创建成功', { exact: true })).toBeVisible()
    await expect(page.getByRole('dialog')).not.toBeVisible()
    const row = page.getByRole('row').filter({ hasText: email })
    await expect(row).toBeVisible()
    await expect(row).toContainText(fullName)
    await expect(row.getByText('启用')).toBeVisible()
  })

  test('creates a superuser', async ({ page, createdUsers }) => {
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)

    await page.getByRole('button', { name: '新增用户' }).click()
    await page.getByPlaceholder('邮箱').fill(email)
    await page.getByPlaceholder('设置密码').first().fill(password)
    await page.getByPlaceholder('设置密码').last().fill(password)
    await page.getByLabel('超级管理员').check()
    await page.getByLabel('启用账号').check()
    await page.getByRole('button', { name: '保存' }).click()

    await expect(page.getByText('用户创建成功', { exact: true })).toBeVisible()
    const row = page.getByRole('row').filter({ hasText: email })
    await expect(row.getByText('超级管理员')).toBeVisible()
  })

  test('edits a user successfully', async ({ page, createdUsers }) => {
    const email = randomEmail()
    const password = randomPassword()
    const originalName = '原始姓名'
    const updatedName = '更新后的姓名'
    createdUsers.push(email)

    await page.getByRole('button', { name: '新增用户' }).click()
    await page.getByPlaceholder('邮箱').fill(email)
    await page.getByPlaceholder('姓名').fill(originalName)
    await page.getByPlaceholder('设置密码').first().fill(password)
    await page.getByPlaceholder('设置密码').last().fill(password)
    await page.getByRole('button', { name: '保存' }).click()
    await expect(page.getByRole('dialog')).not.toBeVisible()

    const row = page.getByRole('row').filter({ hasText: email })
    await row.getByRole('button', { name: '操作' }).click()
    await page.getByRole('menuitem', { name: '编辑用户' }).click()

    await page.getByPlaceholder('姓名').fill(updatedName)
    await page.getByRole('button', { name: '保存' }).click()

    await expect(page.getByText('用户更新成功', { exact: true })).toBeVisible()
    await expect(page.getByText(updatedName)).toBeVisible()
  })

  test('deletes a user successfully', async ({ page, createdUsers }) => {
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)

    await page.getByRole('button', { name: '新增用户' }).click()
    await page.getByPlaceholder('邮箱').fill(email)
    await page.getByPlaceholder('设置密码').first().fill(password)
    await page.getByPlaceholder('设置密码').last().fill(password)
    await page.getByRole('button', { name: '保存' }).click()
    await expect(page.getByRole('dialog')).not.toBeVisible()

    const row = page.getByRole('row').filter({ hasText: email })
    await row.getByRole('button', { name: '操作' }).click()
    await page.getByRole('menuitem', { name: '删除用户' }).click()
    await page.getByRole('button', { name: '删除', exact: true }).click()

    await expect(page.getByText('用户删除成功', { exact: true })).toBeVisible()
    await expect(
      page.getByRole('row').filter({ hasText: email }),
    ).not.toBeVisible()
  })

  test('current user row has no actions menu', async ({ page }) => {
    const row = page.getByRole('row').filter({ hasText: firstSuperuser })
    await expect(row.getByRole('button', { name: '操作' })).toHaveCount(0)
  })

  test('cancel closes the creation dialog', async ({ page }) => {
    await page.getByRole('button', { name: '新增用户' }).click()
    await page.getByPlaceholder('邮箱').fill('test@example.com')
    await page.getByRole('button', { name: '取消' }).click()

    await expect(page.getByRole('dialog')).not.toBeVisible()
  })

  test('validates email and password fields', async ({ page }) => {
    await page.getByRole('button', { name: '新增用户' }).click()

    await page.getByPlaceholder('邮箱').fill('invalid-email')
    await page.getByPlaceholder('邮箱').blur()
    await expect(page.getByText('请输入有效的邮箱地址')).toBeVisible()

    await page.getByPlaceholder('邮箱').fill(randomEmail())
    await page.getByPlaceholder('设置密码').first().fill('short')
    await page.getByPlaceholder('设置密码').last().fill('short')
    await page.getByRole('button', { name: '保存' }).click()
    await expect(page.getByText('密码至少需要 8 个字符')).toBeVisible()

    await page
      .getByPlaceholder('设置密码')
      .first()
      .fill(randomPassword())
    await page
      .getByPlaceholder('设置密码')
      .last()
      .fill('different12345')
    await page.getByRole('button', { name: '保存' }).click()
    await expect(page.getByText('两次输入的密码不一致')).toBeVisible()
  })

  test('shows the duplicate email error from the server', async ({
    page,
    createdUsers,
  }) => {
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)

    for (const attempt of [1, 2]) {
      await page.getByRole('button', { name: '新增用户' }).click()
      await page.getByPlaceholder('邮箱').fill(email)
      await page.getByPlaceholder('设置密码').first().fill(password)
      await page.getByPlaceholder('设置密码').last().fill(password)
      await page.getByRole('button', { name: '保存' }).click()
      if (attempt === 1) {
        await expect(page.getByRole('dialog')).not.toBeVisible()
      }
    }

    await expect(page.getByText('该邮箱已被注册', { exact: true })).toBeVisible()
  })
})

test.describe('Admin page access control', () => {
  test('non-superuser is redirected away from users page', async ({
    page,
    request,
    createdUsers,
  }) => {
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)
    await createUser(request, { email, password })

    await logInUser(page, email, password)
    await page.goto('/system/users')

    await page.waitForURL('/')
    await expect(page.getByRole('heading', { name: '用户管理', exact: true })).toHaveCount(0)
  })

  test('logged-out visitor is redirected to login', async ({ page }) => {
    await page.goto('/system/users')
    await page.waitForURL('/login')
  })

  test('superuser sees users created by others', async ({
    page,
    request,
    createdUsers,
  }) => {
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)
    await createUser(request, { email, password })

    await logInUser(page, firstSuperuser, firstSuperuserPassword)
    await page.goto('/system/users')
    await expect(page.getByRole('row').filter({ hasText: email })).toBeVisible()
  })
})
