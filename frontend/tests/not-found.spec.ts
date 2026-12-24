import { expect, test } from './fixtures'
import { firstSuperuser, firstSuperuserPassword } from './config'
import { logInUser } from './utils/user'

test.use({ storageState: { cookies: [], origins: [] } })

test('logged-out visitor on an unknown route sees the 404 page and is sent to login from home', async ({
  page,
}) => {
  await page.goto('/this-page-does-not-exist')

  await expect(page.getByTestId('not-found')).toBeVisible()
  await expect(page.getByText('404')).toBeVisible()
  await expect(page.getByText('你访问的页面不存在。')).toBeVisible()

  await page.getByRole('link', { name: '返回首页' }).click()
  await page.waitForURL('/login')
})

test('logged-in user sees the 404 page and can go back home', async ({
  page,
}) => {
  await logInUser(page, firstSuperuser, firstSuperuserPassword)
  await page.goto('/this-page-does-not-exist')

  await expect(page.getByTestId('not-found')).toBeVisible()
  await expect(page.getByText('404')).toBeVisible()
  await expect(page.getByText('你访问的页面不存在。')).toBeVisible()

  await page.getByRole('link', { name: '返回首页' }).click()
  await page.waitForURL('/')
  await expect(page.getByTestId('welcome-message')).toBeVisible()
})

test('closing the 404 page navigates back to the dashboard', async ({
  page,
}) => {
  await logInUser(page, firstSuperuser, firstSuperuserPassword)
  await page.goto('/missing/page')

  await expect(page.getByTestId('not-found')).toBeVisible()
  await page.getByRole('link', { name: '返回首页' }).click()
  await page.waitForURL('/')
})
