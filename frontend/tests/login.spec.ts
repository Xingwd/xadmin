import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'
import { firstSuperuser, firstSuperuserPassword } from './config'
import { randomPassword } from './utils/random'
import { createInactiveUser } from './utils/user'

test.use({ storageState: { cookies: [], origins: [] } })

const fillForm = async (page: Page, email: string, password: string) => {
  await page.getByTestId('email-input').fill(email)
  await page.getByTestId('password-input').fill(password)
}

test('inputs are visible, empty and editable', async ({ page }) => {
  await page.goto('/login')

  for (const testId of ['email-input', 'password-input']) {
    const input = page.getByTestId(testId)
    await expect(input).toBeVisible()
    await expect(input).toHaveText('')
    await expect(input).toBeEditable()
  }
})

test('login button and links are visible', async ({ page }) => {
  await page.goto('/login')

  await expect(page.getByRole('button', { name: '登录' })).toBeVisible()
  await expect(page.getByRole('link', { name: '忘记密码？' })).toBeVisible()
  await expect(page.getByRole('link', { name: '注册' })).toBeVisible()
})

test('forgot password link navigates to recovery page', async ({ page }) => {
  await page.goto('/login')

  await page.getByRole('link', { name: '忘记密码？' }).click()
  await expect(page).toHaveURL(/\/recover-password$/)
  await expect(page.getByRole('heading', { name: '找回密码' })).toBeVisible()
})

test('log in with valid email and password', async ({ page }) => {
  await page.goto('/login')

  await fillForm(page, firstSuperuser, firstSuperuserPassword)
  await page.getByRole('button', { name: '登录' }).click()

  await page.waitForURL('/')
  await expect(page.getByTestId('welcome-message')).toContainText(
    firstSuperuser,
  )
})

test('log in with empty identifier shows validation message', async ({
  page,
}) => {
  await page.goto('/login')

  await page.getByTestId('email-input').fill('')
  await page.getByTestId('password-input').fill(firstSuperuserPassword)
  await page.getByRole('button', { name: '登录' }).click()

  await expect(page.getByText('请输入用户名或邮箱')).toBeVisible()
})

test('log in with username and password', async ({ page }) => {
  await page.goto('/login')

  await fillForm(page, firstSuperuser, firstSuperuserPassword)
  await page.getByRole('button', { name: '登录' }).click()

  await page.waitForURL('/')
  await expect(page.getByTestId('welcome-message')).toBeVisible()
})

test('log in with weak password shows validation message', async ({
  page,
}) => {
  await page.goto('/login')

  await fillForm(page, firstSuperuser, 'short')
  await page.getByRole('button', { name: '登录' }).click()

  await expect(page.getByText('密码至少需要 8 个字符')).toBeVisible()
})

test('log in with incorrect password shows credential error', async ({
  page,
}) => {
  await page.goto('/login')

  await fillForm(page, firstSuperuser, randomPassword())
  await page.getByRole('button', { name: '登录' }).click()

  await expect(page.getByTestId('form-error')).toHaveText('用户名/邮箱或密码错误')
})

test('log in with inactive account shows disabled error', async ({
  page,
  request,
  createdUsers,
}) => {
  const { email, password } = await createInactiveUser(request)
  createdUsers.push(email)

  await page.goto('/login')
  await fillForm(page, email, password)
  await page.getByRole('button', { name: '登录' }).click()

  await expect(page.getByTestId('form-error')).toHaveText('账号已被禁用')
})

test('logged-out user cannot access protected routes', async ({ page }) => {
  await page.goto('/')

  await page.waitForURL('/login')
})

test('successful log out clears token and redirects to login', async ({
  page,
}) => {
  await page.goto('/login')
  await fillForm(page, firstSuperuser, firstSuperuserPassword)
  await page.getByRole('button', { name: '登录' }).click()
  await page.waitForURL('/')

  await page.getByTestId('user-menu').click()
  await page.getByRole('menuitem', { name: '退出登录' }).click()
  await page.waitForURL('/login')

  const token = await page.evaluate(() => localStorage.getItem('access_token'))
  expect(token).toBeNull()
})

test('redirects to /login when token is wrong', async ({ page }) => {
  await page.goto('/login')
  await page.evaluate(() => {
    localStorage.setItem('access_token', 'invalid_token')
  })

  await page.goto('/')
  await page.waitForURL('/login')
  await expect(page.getByRole('button', { name: '登录' })).toBeVisible()
})
