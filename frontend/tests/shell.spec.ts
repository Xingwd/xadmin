import { expect, test } from './fixtures'
import { firstSuperuser, firstSuperuserPassword } from './config'
import { randomEmail, randomPassword } from './utils/random'
import { createUser, logInUser } from './utils/user'

test.use({ storageState: { cookies: [], origins: [] } })

test.describe('authenticated shell', () => {
  test.beforeEach(async ({ page }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)
  })

  test('dashboard greets the current user', async ({ page }) => {
    await expect(page.getByTestId('welcome-message')).toHaveText(
      `Hi, ${firstSuperuser} 👋`,
    )
    await expect(
      page.getByText('欢迎回来，很高兴再次见到你！'),
    ).toBeVisible()
  })

  test('sidebar shows navigation for a superuser and marks the active route', async ({
    page,
  }) => {
    const nav = page.getByRole('navigation', { name: '主导航' })
    for (const label of ['仪表盘', '条目', '角色管理', '用户管理']) {
      await expect(
        nav.getByRole('link', { name: label, exact: true }),
      ).toBeVisible()
    }
    await expect(
      nav.getByRole('link', { name: '仪表盘', exact: true }),
    ).toHaveAttribute('aria-current', 'page')
    await expect(
      nav.getByRole('link', { name: '条目', exact: true }),
    ).not.toHaveAttribute('aria-current', 'page')
  })

  test('user menu shows identity, links to settings and logs out', async ({
    page,
  }) => {
    await page.getByTestId('user-menu').click()
    await expect(page.getByRole('menu')).toContainText(firstSuperuser)
    await expect(
      page.getByRole('menuitem', { name: '用户设置' }),
    ).toBeVisible()

    await page.getByRole('menuitem', { name: '退出登录' }).click()
    await page.waitForURL('/login')

    const token = await page.evaluate(() => localStorage.getItem('access_token'))
    expect(token).toBeNull()

    await page.goto('/items')
    await page.waitForURL('/login')
  })

  test('user menu navigates to settings', async ({ page }) => {
    await page.getByTestId('user-menu').click()
    await page.getByRole('menuitem', { name: '用户设置' }).click()
    await page.waitForURL('/routine/user-info')
    await expect(
      page.getByRole('tab', { name: '我的资料' }),
    ).toBeVisible()
  })
})

test.describe('regular user shell', () => {
  test('sidebar hides Admin for a non-superuser and admin route redirects', async ({
    page,
    request,
    createdUsers,
  }) => {
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)
    await createUser(request, { email, password })

    await logInUser(page, email, password)

    const nav = page.getByRole('navigation', { name: '主导航' })
    await expect(nav.getByRole('link', { name: '仪表盘', exact: true })).toBeVisible()
    await expect(nav.getByRole('link', { name: '条目', exact: true })).toBeVisible()
    await expect(nav.getByRole('link', { name: '角色管理', exact: true })).toHaveCount(0)
    await expect(nav.getByRole('link', { name: '用户管理', exact: true })).toHaveCount(0)

    await page.goto('/system/users')
    await page.waitForURL('/')
  })
})

test.describe('auth pages stay outside the app shell', () => {
  test('login page has no sidebar navigation', async ({ page }) => {
    await page.goto('/login')
    await expect(page.getByRole('heading', { name: '登录账号' })).toBeVisible()
    await expect(page.getByRole('navigation', { name: '主导航' })).toHaveCount(0)
    await expect(page.getByTestId('user-menu')).toHaveCount(0)
  })
})

test.describe('narrow viewport', () => {
  test.use({ viewport: { width: 390, height: 844 } })

  test.beforeEach(async ({ page }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)
  })

  test('sidebar is hidden and navigation is reachable through the toggle', async ({
    page,
  }) => {
    await expect(page.getByRole('navigation', { name: '主导航' })).toBeHidden()

    await page.getByRole('button', { name: '打开侧边栏' }).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog.getByRole('link', { name: '仪表盘' })).toBeVisible()

    await dialog.getByRole('link', { name: '条目' }).click()
    await page.waitForURL('/items')
    await expect(
      page.getByRole('heading', { name: '条目', exact: true }),
    ).toBeVisible()
  })

  test('content area scrolls without horizontal overflow', async ({ page }) => {
    await page.goto('/routine/user-info')
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    )
    expect(overflow).toBeLessThanOrEqual(1)
  })

  test('theme and user menu remain available in the navbar', async ({
    page,
  }) => {
    await expect(page.getByTestId('theme-button')).toBeVisible()
    await expect(page.getByRole('button', { name: '打开侧边栏' })).toBeVisible()

    await page.getByRole('button', { name: '打开侧边栏' }).click()
    const dialog = page.getByRole('dialog')
    await dialog.getByTestId('user-menu').click()
    await expect(
      page.getByRole('menuitem', { name: '用户设置' }),
    ).toBeVisible()
  })
})
