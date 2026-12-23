import { expect, test, type Page } from '@playwright/test'
import { gotoHome, gotoPermissions, gotoRoles, gotoUsers, setLocaleCookie, switchLocale, switchLoginLocale } from './helpers/shell'

async function markPage(page: Page): Promise<void> {
  await page.evaluate(() => {
    ;(window as unknown as { __i18nMarker?: string }).__i18nMarker = 'alive'
  })
}

async function markerAlive(page: Page): Promise<string | undefined> {
  return page.evaluate(() => (window as unknown as { __i18nMarker?: string }).__i18nMarker)
}

test.describe('shell i18n', () => {
  test('切换语言后文案立即更新，不整页刷新，保留路由与表单输入', async ({ page }) => {
    await gotoUsers(page)
    const search = page.getByRole('textbox', { name: '搜索' })
    await search.fill('preserved-keyword')
    await expect.poll(() => new URL(page.url()).searchParams.get('quick_search')).toBe('preserved-keyword')

    await markPage(page)
    let documentNavigations = 0
    page.on('request', (request) => {
      if (request.isNavigationRequest() && request.resourceType() === 'document') documentNavigations += 1
    })

    await switchLocale(page, 'English')

    await expect(page.getByRole('columnheader', { name: 'Email' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Add' })).toBeVisible()
    await expect(page.getByRole('textbox', { name: 'Search' })).toHaveValue('preserved-keyword')
    const url = new URL(page.url())
    expect(url.pathname).toBe('/system/users')
    expect(url.searchParams.get('quick_search')).toBe('preserved-keyword')
    expect(await markerAlive(page)).toBe('alive')
    expect(documentNavigations).toBe(0)
  })

  test('登录页切换语言不整页刷新', async ({ browser }) => {
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await setLocaleCookie(page)
      await page.goto('/login')
      await expect(page.getByTestId('login-submit')).toHaveText('登录')
      await markPage(page)
      await switchLoginLocale(page, 'English')
      await expect(page.getByTestId('login-submit')).toHaveText('Sign in')
      expect(await markerAlive(page)).toBe('alive')
    }
    finally {
      await context.close()
    }
  })

  test('含尖括号的权限码说明按字面渲染', async ({ page }) => {
    await gotoPermissions(page)
    await page.getByRole('button', { name: '新增' }).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog).toBeVisible()
    await expect(dialog).toContainText('格式为 <domain>:<resource>:<action>')
    await expect(dialog).toContainText('权限码格式为 <domain>:<resource>:<action>')
  })

  test('跨命名空间同名 key 不互相覆盖', async ({ page }) => {
    await gotoPermissions(page)
    await expect(page.getByRole('columnheader', { name: '名称' })).toBeVisible()

    await gotoRoles(page)
    await expect(page.getByRole('columnheader', { name: '角色名称' })).toBeVisible()
    await expect(page.getByRole('columnheader', { name: '名称', exact: true })).toHaveCount(0)
  })

  test('日期格式随语言变化', async ({ page }) => {
    const timestamp = '2026-12-23T12:00:00Z'
    const usersPattern = /\/api\/v1\/users\/\?/
    await page.route(usersPattern, route => route.fulfill({
      json: {
        data: [{
          id: '00000000-0000-0000-0000-000000000001',
          email: 'date-format@example.com',
          full_name: 'Date Format',
          is_active: true,
          is_superuser: false,
          source: 'system',
          roles: [],
          last_login_at: null,
          updated_at: timestamp,
          created_at: timestamp,
        }],
        count: 1,
      },
    }))
    try {
      await gotoUsers(page)
      const row = page.getByRole('row').filter({ hasText: 'date-format@example.com' })
      await expect(row).toBeVisible()
      await expect(row).toContainText(/\d{4}\/\d{1,2}\/\d{1,2}/)

      await switchLocale(page, 'English')

      await expect(page.getByRole('columnheader', { name: 'Email' })).toBeVisible()
      await expect(row).toContainText(/\d{1,2}\/\d{1,2}\/\d{4}/)
    }
    finally {
      await page.unroute(usersPattern)
    }
  })

  test('数字格式随语言变化', async ({ page }) => {
    await page.route('**/api/v1/users/home', route => route.fulfill({
      json: {
        logins_1w: 1_234_567,
        previous_logins_1w: 0,
        logins_1m: 0,
        previous_logins_1m: 0,
        operations_1w: 0,
        previous_operations_1w: 0,
        operations_1m: 0,
        previous_operations_1m: 0,
        behavior_1w: [],
        behavior_1m: [],
        menus: [],
      },
    }))
    try {
      await gotoHome(page)
      const stat = page.getByTestId('home-stat-logins1w')
      await expect(stat).toHaveText('123.5万')

      await switchLocale(page, 'English')

      await expect(stat).toHaveText('1.2M')
    }
    finally {
      await page.unroute('**/api/v1/users/home')
    }
  })
})
