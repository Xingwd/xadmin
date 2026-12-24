import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'
import { randomEmail, randomPassword } from './utils/random'

test.use({ storageState: { cookies: [], origins: [] } })

const fillForm = async (
  page: Page,
  fullName: string,
  email: string,
  password: string,
  confirmPassword: string,
) => {
  await page.getByTestId('full-name-input').fill(fullName)
  await page.getByTestId('email-input').fill(email)
  await page.getByTestId('password-input').fill(password)
  await page.getByTestId('confirm-password-input').fill(confirmPassword)
}

test('inputs are visible, empty and editable', async ({ page }) => {
  await page.goto('/signup')

  for (const testId of [
    'full-name-input',
    'email-input',
    'password-input',
    'confirm-password-input',
  ]) {
    const input = page.getByTestId(testId)
    await expect(input).toBeVisible()
    await expect(input).toHaveText('')
    await expect(input).toBeEditable()
  }
})

test('sign up button and login link are visible', async ({ page }) => {
  await page.goto('/signup')

  await expect(page.getByRole('button', { name: '注册' })).toBeVisible()
  await expect(page.getByRole('link', { name: '登录' })).toBeVisible()
})

test('sign up with valid name, email, and password', async ({
  page,
  createdUsers,
}) => {
  const email = randomEmail()
  const password = randomPassword()
  createdUsers.push(email)

  await page.goto('/signup')
  await fillForm(page, '测试用户', email, password, password)
  await page.getByRole('button', { name: '注册' }).click()

  await expect(page).toHaveURL(/\/login$/)
})

test('sign up with invalid email', async ({ page }) => {
  await page.goto('/signup')

  await fillForm(page, '测试用户', 'invalid-email', 'changethis', 'changethis')
  await page.getByRole('button', { name: '注册' }).click()

  await expect(page.getByText('请输入有效的邮箱地址')).toBeVisible()
})

test('sign up with existing email', async ({ page, createdUsers }) => {
  const email = randomEmail()
  const password = randomPassword()
  createdUsers.push(email)

  await page.goto('/signup')
  await fillForm(page, '测试用户', email, password, password)
  await page.getByRole('button', { name: '注册' }).click()
  await expect(page).toHaveURL(/\/login$/)

  await page.goto('/signup')
  await fillForm(page, '测试用户', email, password, password)
  await page.getByRole('button', { name: '注册' }).click()

  await expect(page.getByTestId('form-error')).toHaveText('该邮箱已被注册')
})

test('sign up with weak password', async ({ page }) => {
  await page.goto('/signup')

  await fillForm(page, '测试用户', randomEmail(), 'weak', 'weak')
  await page.getByRole('button', { name: '注册' }).click()

  await expect(page.getByText('密码至少需要 8 个字符')).toBeVisible()
})

test('sign up with mismatched passwords', async ({ page }) => {
  await page.goto('/signup')

  await fillForm(
    page,
    '测试用户',
    randomEmail(),
    randomPassword(),
    randomPassword(),
  )
  await page.getByRole('button', { name: '注册' }).click()

  await expect(page.getByText('两次输入的密码不一致')).toBeVisible()
})

test('sign up with missing full name', async ({ page }) => {
  const password = randomPassword()

  await page.goto('/signup')
  await fillForm(page, '', randomEmail(), password, password)
  await page.getByRole('button', { name: '注册' }).click()

  await expect(page.getByText('请输入姓名')).toBeVisible()
})

test('sign up with missing email', async ({ page }) => {
  const password = randomPassword()

  await page.goto('/signup')
  await fillForm(page, '测试用户', '', password, password)
  await page.getByRole('button', { name: '注册' }).click()

  await expect(page.getByText('请输入有效的邮箱地址')).toBeVisible()
})

test('sign up with missing password', async ({ page }) => {
  await page.goto('/signup')
  await fillForm(page, '测试用户', randomEmail(), '', '')
  await page.getByRole('button', { name: '注册' }).click()

  await expect(page.getByText('请输入密码')).toBeVisible()
})
