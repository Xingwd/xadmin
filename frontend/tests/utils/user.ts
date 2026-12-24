import { expect, type APIRequestContext, type Page } from '@playwright/test'
import { firstSuperuser, firstSuperuserPassword } from '../config'

export async function getSuperuserHeaders(request: APIRequestContext) {
  const tokenResponse = await request.post('/api/v1/login/access-token', {
    form: {
      username: firstSuperuser,
      password: firstSuperuserPassword,
    },
  })
  const { access_token } = await tokenResponse.json()
  return { Authorization: `Bearer ${access_token}` }
}

export async function signUpNewUser(
  page: Page,
  name: string,
  email: string,
  password: string,
) {
  await page.goto('/signup')

  await page.getByTestId('full-name-input').fill(name)
  await page.getByTestId('email-input').fill(email)
  await page.getByTestId('password-input').fill(password)
  await page.getByTestId('confirm-password-input').fill(password)
  await page.getByRole('button', { name: '注册' }).click()
  await expect(page).toHaveURL(/\/login$/)
}

export async function logInUser(page: Page, email: string, password: string) {
  await page.goto('/login')

  await page.getByTestId('email-input').fill(email)
  await page.getByTestId('password-input').fill(password)
  await page.getByRole('button', { name: '登录' }).click()
  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByTestId('welcome-message')).toBeVisible()
}

export async function createUser(
  request: APIRequestContext,
  { email, password, fullName = 'Test User' }: { email: string; password: string; fullName?: string },
) {
  const headers = await getSuperuserHeaders(request)
  const response = await request.post('/api/v1/users/', {
    headers,
    data: { email, password, full_name: fullName },
  })
  if (!response.ok()) {
    throw new Error(
      `Could not create user ${email}: ${response.status()} ${await response.text()}`,
    )
  }
  return (await response.json()) as { id: string; email: string; full_name: string | null }
}

export async function createInactiveUser(request: APIRequestContext) {
  const headers = await getSuperuserHeaders(request)

  const email = `test_${Math.random().toString(36).substring(7)}@example.com`
  const password = `${Math.random().toString(36).substring(2)}${Math.random().toString(36).substring(2)}`

  const userResponse = await request.post('/api/v1/users/', {
    headers,
    data: { email, password },
  })
  const user = await userResponse.json()

  await request.patch(`/api/v1/users/${user.id}`, {
    headers,
    data: { is_active: false },
  })

  return { email, password }
}

export async function deleteUsersByEmail(
  request: APIRequestContext,
  emails: string[],
) {
  if (emails.length === 0) return

  const headers = await getSuperuserHeaders(request)
  const usersResponse = await request.get('/api/v1/users/', {
    headers,
    params: { skip: 0, limit: 1000 },
  })
  const { data } = await usersResponse.json()

  for (const user of data as { id: string; email: string }[]) {
    if (emails.includes(user.email)) {
      await request.delete(`/api/v1/users/${user.id}`, { headers })
    }
  }
}
