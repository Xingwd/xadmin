import type { APIRequestContext, Page } from '@playwright/test'
import { expect, test } from './fixtures'
import { firstSuperuser, firstSuperuserPassword } from './config'
import { randomEmail, randomPassword } from './utils/random'
import { createUser, logInUser } from './utils/user'

test.use({ storageState: { cookies: [], origins: [] } })

const tabs = ['我的资料', '修改密码', '危险区域']

async function createAndLogin(
  page: Page,
  request: APIRequestContext,
  createdUsers: string[],
  fullName = 'Test User',
) {
  const email = randomEmail()
  const password = randomPassword()
  createdUsers.push(email)
  await createUser(request, { email, password, fullName })
  await logInUser(page, email, password)
  return { email, password }
}

test.describe('user settings shell', () => {
  test.beforeEach(async ({ page }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)
    await page.goto('/routine/user-info')
  })

  test('shows the page heading and three tabs with profile active by default', async ({
    page,
  }) => {
    await expect(
      page.getByRole('heading', { name: '用户设置' }),
    ).toBeVisible()
    for (const tab of tabs) {
      await expect(page.getByRole('tab', { name: tab })).toBeVisible()
    }
    await expect(
      page.getByRole('tab', { name: '我的资料' }),
    ).toHaveAttribute('aria-selected', 'true')
  })

  test('switches between tabs', async ({ page }) => {
    await page.getByRole('tab', { name: '修改密码' }).click()
    await expect(
      page.getByRole('heading', { name: '修改密码' }),
    ).toBeVisible()
    await page.getByRole('tab', { name: '危险区域' }).click()
    await expect(
      page.getByRole('heading', { name: '删除账户' }),
    ).toBeVisible()
  })
})

test.describe('edit user profile', () => {
  test('edits full name with a valid name', async ({
    page,
    request,
    createdUsers,
  }) => {
    await createAndLogin(page, request, createdUsers)
    await page.goto('/routine/user-info')
    const updatedName = '测试用户二号'

    await page.getByRole('button', { name: '编辑' }).click()
    await page.getByLabel('姓名').fill(updatedName)
    await page.getByRole('button', { name: '保存' }).click()

    await expect(page.getByText('用户资料更新成功', { exact: true })).toBeVisible()
    await expect(
      page.locator('form').getByText(updatedName, { exact: true }),
    ).toBeVisible()
  })

  test('edits the email with a valid email', async ({
    page,
    request,
    createdUsers,
  }) => {
    await createAndLogin(page, request, createdUsers)
    await page.goto('/routine/user-info')
    const updatedEmail = randomEmail()

    await page.getByRole('button', { name: '编辑' }).click()
    await page.getByLabel('邮箱').fill(updatedEmail)
    await page.getByRole('button', { name: '保存' }).click()

    await expect(page.getByText('用户资料更新成功', { exact: true })).toBeVisible()
    await expect(
      page.locator('form').getByText(updatedEmail, { exact: true }),
    ).toBeVisible()
  })

  test('shows a validation error for an invalid email', async ({
    page,
    request,
    createdUsers,
  }) => {
    await createAndLogin(page, request, createdUsers)
    await page.goto('/routine/user-info')

    await page.getByRole('button', { name: '编辑' }).click()
    await page.getByLabel('邮箱').fill('')
    await page.getByLabel('邮箱').blur()

    await expect(page.getByText('请输入有效的邮箱地址')).toBeVisible()
  })

  test('cancel restores the original name and email', async ({
    page,
    request,
    createdUsers,
  }) => {
    const { email } = await createAndLogin(page, request, createdUsers)
    await page.goto('/routine/user-info')

    await page.getByRole('button', { name: '编辑' }).click()
    await page.getByLabel('姓名').fill('Should Not Persist')
    await page.getByLabel('邮箱').fill(randomEmail())
    await page.getByRole('button', { name: '取消' }).first().click()

    const form = page.locator('form')
    await expect(form.getByText('Test User', { exact: true })).toBeVisible()
    await expect(form.getByText(email, { exact: true })).toBeVisible()
  })
})

test.describe('change password', () => {
  test('updates the password successfully and allows logging in with it', async ({
    page,
    request,
    createdUsers,
  }) => {
    const { email, password } = await createAndLogin(
      page,
      request,
      createdUsers,
    )
    const newPassword = randomPassword()
    await page.goto('/routine/user-info')
    await page.getByRole('tab', { name: '修改密码' }).click()

    await page.getByTestId('current-password-input').fill(password)
    await page.getByTestId('new-password-input').fill(newPassword)
    await page.getByTestId('confirm-password-input').fill(newPassword)
    await page.getByRole('button', { name: '更新密码' }).click()

    await expect(page.getByText('密码已更新', { exact: true })).toBeVisible()

    await page.getByTestId('user-menu').click()
    await page.getByRole('menuitem', { name: '退出登录' }).click()
    await page.waitForURL('/login')

    await logInUser(page, email, newPassword)
  })

  test('rejects a weak new password', async ({
    page,
    request,
    createdUsers,
  }) => {
    const { password } = await createAndLogin(page, request, createdUsers)
    await page.goto('/routine/user-info')
    await page.getByRole('tab', { name: '修改密码' }).click()

    await page.getByTestId('current-password-input').fill(password)
    await page.getByTestId('new-password-input').fill('weak')
    await page.getByTestId('confirm-password-input').fill('weak')
    await page.getByRole('button', { name: '更新密码' }).click()

    await expect(page.getByText('密码至少需要 8 个字符')).toBeVisible()
  })

  test('rejects mismatched new passwords', async ({
    page,
    request,
    createdUsers,
  }) => {
    const { password } = await createAndLogin(page, request, createdUsers)
    await page.goto('/routine/user-info')
    await page.getByRole('tab', { name: '修改密码' }).click()

    await page.getByTestId('current-password-input').fill(password)
    await page.getByTestId('new-password-input').fill(randomPassword())
    await page.getByTestId('confirm-password-input').fill(randomPassword())
    await page.getByRole('button', { name: '更新密码' }).click()

    await expect(page.getByText('两次输入的密码不一致')).toBeVisible()
  })

  test('rejects the same password as the current one', async ({
    page,
    request,
    createdUsers,
  }) => {
    const { password } = await createAndLogin(page, request, createdUsers)
    await page.goto('/routine/user-info')
    await page.getByRole('tab', { name: '修改密码' }).click()

    await page.getByTestId('current-password-input').fill(password)
    await page.getByTestId('new-password-input').fill(password)
    await page.getByTestId('confirm-password-input').fill(password)
    await page.getByRole('button', { name: '更新密码' }).click()

    await expect(page.getByText('新密码不能与当前密码相同', { exact: true })).toBeVisible()
  })
})

test.describe('danger zone', () => {
  test('deletes the account and redirects to login', async ({
    page,
    request,
    createdUsers,
  }) => {
    await createAndLogin(page, request, createdUsers)
    await page.goto('/routine/user-info')
    await page.getByRole('tab', { name: '危险区域' }).click()

    await page.getByRole('button', { name: '删除账户' }).click()
    await expect(page.getByRole('dialog')).toBeVisible()
    await page.getByRole('button', { name: '删除', exact: true }).click()

    await expect(page.getByText('你的账户已成功删除', { exact: true })).toBeVisible()
    await page.waitForURL('/login')

    await page.goto('/routine/user-info')
    await page.waitForURL('/login')
  })

  test('superuser is not allowed to delete their own account', async ({
    page,
  }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)
    await page.goto('/routine/user-info')
    await page.getByRole('tab', { name: '危险区域' }).click()

    await page.getByRole('button', { name: '删除账户' }).click()
    await page.getByRole('button', { name: '删除', exact: true }).click()

    await expect(
      page.getByText('超级用户不允许删除自己的账户', { exact: true }),
    ).toBeVisible()
    await expect(page).toHaveURL(/\/routine\/user-info\/?$/)
    await expect(page.getByTestId('user-menu')).toBeVisible()
  })
})

test.describe('appearance', () => {
  test.beforeEach(async ({ page }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)
    await page.goto('/routine/user-info')
  })

  test('theme toggle is visible and switches dark mode', async ({ page }) => {
    await page.getByTestId('theme-button').click()
    await expect(page.locator('html')).toHaveClass(/dark/)

    await page.getByTestId('theme-button').click()
    await expect(page.locator('html')).toHaveClass(/light/)
  })

  test('selected theme is preserved across reload and sessions', async ({
    page,
  }) => {
    if (
      await page.locator('html').evaluate((el) => el.classList.contains('dark'))
    ) {
      await page.getByTestId('theme-button').click()
    }
    await page.getByTestId('theme-button').click()
    await expect(page.locator('html')).toHaveClass(/dark/)

    await page.reload()
    await expect(page.locator('html')).toHaveClass(/dark/)

    await page.getByTestId('user-menu').click()
    await page.getByRole('menuitem', { name: '退出登录' }).click()
    await page.waitForURL('/login')
    await logInUser(page, firstSuperuser, firstSuperuserPassword)

    await expect(page.locator('html')).toHaveClass(/dark/)
  })
})
