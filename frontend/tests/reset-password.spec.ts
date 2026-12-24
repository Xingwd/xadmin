import { expect, test } from './fixtures'
import { waitForEmailHtml } from './utils/mailpit'
import { randomEmail, randomPassword } from './utils/random'
import { logInUser, signUpNewUser } from './utils/user'

test.use({ storageState: { cookies: [], origins: [] } })

const resetPath = '/reset-password?token='

test('password recovery title is visible', async ({ page }) => {
  await page.goto('/recover-password')

  await expect(
    page.getByRole('heading', { name: '找回密码' }),
  ).toBeVisible()
})

test('recovery email input is visible, empty and editable', async ({
  page,
}) => {
  await page.goto('/recover-password')

  const input = page.getByTestId('email-input')
  await expect(input).toBeVisible()
  await expect(input).toHaveText('')
  await expect(input).toBeEditable()
})

test('continue button and login link are visible', async ({ page }) => {
  await page.goto('/recover-password')

  await expect(page.getByRole('button', { name: '继续' })).toBeVisible()
  await expect(page.getByRole('link', { name: '登录' })).toBeVisible()
})

test('recover password rejects invalid email', async ({ page }) => {
  await page.goto('/recover-password')

  await page.getByTestId('email-input').fill('invalid-email')
  await page.getByRole('button', { name: '继续' }).click()

  await expect(page.getByText('请输入有效的邮箱地址')).toBeVisible()
})

test('user can reset password successfully using the link', async ({
  page,
  request,
  createdUsers,
}) => {
  const email = randomEmail()
  const password = randomPassword()
  const newPassword = randomPassword()
  createdUsers.push(email)

  await signUpNewUser(page, '测试用户', email, password)

  await page.goto('/recover-password')
  await page.getByTestId('email-input').fill(email)
  await page.getByRole('button', { name: '继续' }).click()

  const emailHtml = await waitForEmailHtml({ request, query: `to:${email}` })

  expect(emailHtml).toContain(resetPath)
  const resetUrl = emailHtml.match(/\/reset-password\?token=[^"]+/)?.[0]
  expect(resetUrl).toBeDefined()

  await page.goto(resetUrl!)
  await page.getByTestId('new-password-input').fill(newPassword)
  await page.getByTestId('confirm-password-input').fill(newPassword)
  await page.getByRole('button', { name: '重置密码' }).click()

  await expect(
    page.getByText('密码已更新，请使用新密码登录', { exact: true }),
  ).toBeVisible()

  await logInUser(page, email, newPassword)
})

test('expired or invalid reset link', async ({ page }) => {
  const password = randomPassword()

  await page.goto('/reset-password?token=invalidtoken')
  await page.getByTestId('new-password-input').fill(password)
  await page.getByTestId('confirm-password-input').fill(password)
  await page.getByRole('button', { name: '重置密码' }).click()

  await expect(page.getByTestId('form-error')).toHaveText(
    '重置令牌无效或已过期',
  )
})

test('weak new password validation', async ({
  page,
  request,
  createdUsers,
}) => {
  const email = randomEmail()
  const password = randomPassword()
  createdUsers.push(email)

  await signUpNewUser(page, '测试用户', email, password)

  await page.goto('/recover-password')
  await page.getByTestId('email-input').fill(email)
  await page.getByRole('button', { name: '继续' }).click()

  const emailHtml = await waitForEmailHtml({ request, query: `to:${email}` })
  const resetUrl = emailHtml.match(/\/reset-password\?token=[^"]+/)?.[0]
  expect(resetUrl).toBeDefined()

  await page.goto(resetUrl!)
  await page.getByTestId('new-password-input').fill('123')
  await page.getByTestId('confirm-password-input').fill('123')
  await page.getByRole('button', { name: '重置密码' }).click()

  await expect(page.getByText('密码至少需要 8 个字符')).toBeVisible()
})

test('reset password with mismatched passwords', async ({ page }) => {
  await page.goto('/reset-password?token=invalidtoken')
  await page.getByTestId('new-password-input').fill(randomPassword())
  await page.getByTestId('confirm-password-input').fill(randomPassword())
  await page.getByRole('button', { name: '重置密码' }).click()

  await expect(page.getByText('两次输入的密码不一致')).toBeVisible()
})

test('reset password without token redirects to login', async ({ page }) => {
  await page.goto('/reset-password')

  await page.waitForURL('/login')
})
