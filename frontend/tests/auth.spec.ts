import { expect, test } from '@playwright/test'
import {
  FIRST_SUPERUSER,
  FIRST_SUPERUSER_PASSWORD,
  createPrivateUser,
  deleteTestUser,
  deleteTestUserLogs,
  superuserApi,
} from './helpers/api'
import { gotoUsers, login, setLocaleCookie } from './helpers/shell'

test.describe('认证与访问门控', () => {
  test('登录成功进入首页，登录失败给出错误提示', async ({ browser }) => {
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await page.goto('/login')
      await setLocaleCookie(page)
      await page.reload()
      await page.getByTestId('login-email').fill(FIRST_SUPERUSER)
      await page.getByTestId('login-password').fill('wrong-password')
      await page.getByTestId('login-submit').click()
      await expect(page.getByTestId('login-error')).toBeVisible()
      await expect(page).toHaveURL(/\/login/)

      await page.getByTestId('login-password').fill(FIRST_SUPERUSER_PASSWORD)
      await page.getByTestId('login-submit').click()
      await expect(page).not.toHaveURL(/\/login/)
      await expect(page.getByTestId('home-stat-logins1w')).toBeVisible()
    }
    finally {
      await context.close()
    }
  })

  test('退出登录清除会话并回到登录页，之后访问受保护页被拦截', async ({ browser }) => {
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await login(page)
      await gotoUsers(page)
      await page.getByTestId('user-menu').click()
      await page.getByRole('menuitem', { name: '退出登录' }).click()
      await expect.poll(() => new URL(page.url()).pathname).toBe('/login')
      expect(await context.cookies()).not.toContainEqual(
        expect.objectContaining({ name: 'access_token' }),
      )

      await page.goto('/system/users')
      await expect.poll(() => new URL(page.url()).pathname).toBe('/login')
    }
    finally {
      await context.close()
    }
  })

  test('浏览器里残留过期令牌时自动清理并回到登录页', async ({ browser }) => {
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await context.addCookies([{
        name: 'access_token',
        value: 'stale-token',
        url: process.env.E2E_BASE_URL ?? 'http://localhost:8000',
      }])
      await page.goto('/system/users')
      await expect.poll(() => new URL(page.url()).pathname).toBe('/login')
      expect(await context.cookies()).not.toContainEqual(
        expect.objectContaining({ name: 'access_token' }),
      )
    }
    finally {
      await context.close()
    }
  })

  test('无权限的路由显示 404 页面并给出 403 语义', async ({ browser }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await login(page, user.email, user.password)
      await page.goto('/system/users')
      const notFound = page.getByTestId('not-found')
      await expect(notFound).toBeVisible()
      await expect(notFound).toContainText('403')

      // 菜单按权限过滤：无 system 权限时侧边栏不出现系统管理入口
      await expect(page.getByRole('link', { name: '用户管理' })).toHaveCount(0)
    }
    finally {
      await context.close()
      await deleteTestUserLogs(api, user.email)
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('切换会话后不残留上一个用户的标签页与菜单', async ({ browser }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await login(page)
      await gotoUsers(page)
      await page.getByTestId('user-menu').click()
      await page.getByRole('menuitem', { name: '退出登录' }).click()
      await expect.poll(() => new URL(page.url()).pathname).toBe('/login')

      await login(page, user.email, user.password)
      await expect.poll(() => new URL(page.url()).pathname).toBe('/home')
      await expect(page.getByTestId('tab-system.users')).toHaveCount(0)
      await expect(page.getByRole('link', { name: '用户管理' })).toHaveCount(0)
    }
    finally {
      await context.close()
      await deleteTestUserLogs(api, user.email)
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })
})
