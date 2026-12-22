import { expect, test } from '@playwright/test'
import {
  createPrivateUser,
  createTestRole,
  deleteTestRole,
  deleteTestUser,
  grantRolePermissions,
  replaceUserRoles,
  superuserApi,
  uniqueSuffix,
  userApi,
} from './helpers/api'
import { gotoHome, login } from './helpers/shell'

const ZERO_WEEK = [
  '2026-12-16',
  '2026-12-17',
  '2026-12-18',
  '2026-12-19',
  '2026-12-20',
  '2026-12-21',
  '2026-12-22',
].map(date => ({ date, logins: 0, operations: 0 }))

function zeroMonth() {
  return Array.from({ length: 30 }, (_, index) => {
    const date = new Date(Date.UTC(2026, 10, 23 + index))
    return {
      date: date.toISOString().slice(0, 10),
      logins: 0,
      operations: 0,
    }
  })
}

test.describe('首页仪表盘', () => {
  test('登录后首页加载出统计，无额外权限也可访问', async ({ browser }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await login(page, user.email, user.password)
      await expect.poll(() => new URL(page.url()).pathname).toBe('/home')

      // 本次登录写了一条审计日志：近 1 周/1 月各 1 次登录、1 次操作，上一周期为 0。
      await expect(page.getByTestId('home-stat-logins1w')).toHaveText('1')
      await expect(page.getByTestId('home-stat-operations1w')).toHaveText('1')
      await expect(page.getByTestId('home-stat-logins1m')).toHaveText('1')
      await expect(page.getByTestId('home-stat-operations1m')).toHaveText('1')
      await expect(page.getByTestId('home-ratio-logins1w')).toHaveText('0%')
      await expect(page.getByTestId('home-ratio-operations1w')).toHaveText('0%')

      // 登录不算菜单操作，常用菜单为空态。
      await expect(page.getByTestId('home-menus-empty')).toBeVisible()

      // 有行为记录时渲染趋势图。
      await expect(page.getByRole('img', { name: '近 1 周行为趋势' })).toBeVisible()
      await expect(page.getByRole('img', { name: '近 1 月行为趋势' })).toBeVisible()
    }
    finally {
      await context.close()
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('常用菜单点击可直达对应页面', async ({ browser }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    const user = await createPrivateUser()
    const marker = uniqueSuffix()
    let createdRoleId: string | null = null
    let actorApi: Awaited<ReturnType<typeof userApi>> | null = null
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await grantRolePermissions(api, role.id, ['system:role:read', 'system:role:create'])
      await replaceUserRoles(api, user.id, [role.id])

      // 以该用户身份写一次操作，产生带 menu_code=system.roles 的 30 天内成功日志。
      actorApi = await userApi(user.email, user.password)
      const response = await actorApi.post('/api/v1/roles/', {
        data: { name: `Home E2E ${marker}`, code: `home_e2e_${marker}` },
      })
      expect(response.ok()).toBeTruthy()
      const created = await response.json() as { id: string }
      createdRoleId = created.id
      await actorApi.dispose()
      actorApi = null

      await login(page, user.email, user.password)
      await expect.poll(() => new URL(page.url()).pathname).toBe('/home')

      const menuLink = page.getByRole('link', { name: '角色管理' })
      await expect(menuLink).toBeVisible()
      await menuLink.click()
      await expect.poll(() => new URL(page.url()).pathname).toBe('/system/roles')
      await expect(page.getByTestId('roles-table')).toBeVisible()
    }
    finally {
      await context.close()
      if (actorApi) await actorApi.dispose()
      if (createdRoleId) await deleteTestRole(api, createdRoleId)
      await deleteTestUser(api, user.id)
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('展示环比变化与常用菜单入口', async ({ page }) => {
    await page.route('**/api/v1/users/home', route => route.fulfill({
      json: {
        logins_1w: 3,
        previous_logins_1w: 2,
        logins_1m: 0,
        previous_logins_1m: 0,
        operations_1w: 1,
        previous_operations_1w: 2,
        operations_1m: 5,
        previous_operations_1m: 0,
        behavior_1w: [
          ...ZERO_WEEK.slice(0, 6),
          { date: '2026-12-22', logins: 2, operations: 3 },
        ],
        behavior_1m: [
          ...zeroMonth().slice(0, 29),
          { date: '2026-12-22', logins: 2, operations: 3 },
        ],
        menus: [{ menu: 'system.users', count: 2 }],
      },
    }))
    try {
      await gotoHome(page)
      await expect(page.getByTestId('home-stat-logins1w')).toHaveText('3')
      await expect(page.getByTestId('home-ratio-logins1w')).toHaveText('+50%')
      await expect(page.getByTestId('home-stat-operations1w')).toHaveText('1')
      await expect(page.getByTestId('home-ratio-operations1w')).toHaveText('-50%')
      await expect(page.getByTestId('home-stat-logins1m')).toHaveText('0')
      await expect(page.getByTestId('home-ratio-logins1m')).toHaveText('0%')
      await expect(page.getByTestId('home-stat-operations1m')).toHaveText('5')
      await expect(page.getByTestId('home-ratio-operations1m')).toHaveText('0%')

      await expect(page.getByRole('img', { name: '近 1 周行为趋势' })).toBeVisible()
      await expect(page.getByRole('img', { name: '近 1 月行为趋势' })).toBeVisible()
      await expect(page.getByRole('link', { name: '用户管理' })).toBeVisible()
    }
    finally {
      await page.unroute('**/api/v1/users/home')
    }
  })

  test('空数据时统计为 0 且趋势图与常用菜单显示空态', async ({ page }) => {
    await page.route('**/api/v1/users/home', route => route.fulfill({
      json: {
        logins_1w: 0,
        previous_logins_1w: 0,
        logins_1m: 0,
        previous_logins_1m: 0,
        operations_1w: 0,
        previous_operations_1w: 0,
        operations_1m: 0,
        previous_operations_1m: 0,
        behavior_1w: ZERO_WEEK,
        behavior_1m: zeroMonth(),
        menus: [],
      },
    }))
    try {
      await gotoHome(page)
      await expect(page.getByTestId('home-stat-logins1w')).toHaveText('0')
      await expect(page.getByTestId('home-ratio-logins1w')).toHaveText('0%')
      await expect(page.getByTestId('home-stat-operations1m')).toHaveText('0')
      await expect(page.getByTestId('home-ratio-operations1m')).toHaveText('0%')

      await expect(page.getByTestId('home-behavior-1w-empty')).toBeVisible()
      await expect(page.getByTestId('home-behavior-1m-empty')).toBeVisible()
      await expect(page.locator('svg[aria-roledescription="chart"]')).toHaveCount(0)
      await expect(page.getByTestId('home-menus-empty')).toBeVisible()
    }
    finally {
      await page.unroute('**/api/v1/users/home')
    }
  })
})
