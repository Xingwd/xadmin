import { expect, type Locator, type Page } from '@playwright/test'
import { FIRST_SUPERUSER, FIRST_SUPERUSER_PASSWORD } from './api'

const BASE_URL = process.env.E2E_BASE_URL ?? 'http://localhost:8000'

/** 显式保证 i18n cookie 为 zh-cn，不依赖浏览器语言检测。 */
export async function setLocaleCookie(page: Page, locale = 'zh-cn'): Promise<void> {
  await page.context().addCookies([{
    name: 'xadmin_i18n_locale',
    value: locale,
    url: BASE_URL,
  }])
}

/** 通过登录页的语言下拉切换语言（不刷新页面）。 */
export async function switchLoginLocale(page: Page, name: 'English' | '中文简体'): Promise<void> {
  await page.getByTestId('login-locale-switcher').click()
  await page.getByRole('menuitem', { name }).click()
}

/** 通过后台顶栏的语言下拉切换语言（不刷新页面）。 */
export async function switchLocale(page: Page, name: 'English' | '中文简体'): Promise<void> {
  await page.getByTestId('shell-locale-switcher').click()
  await page.getByRole('menuitem', { name }).click()
}

export async function login(
  page: Page,
  email: string = FIRST_SUPERUSER,
  password: string = FIRST_SUPERUSER_PASSWORD,
): Promise<void> {
  if (!new URL(page.url()).pathname.startsWith('/login')) {
    await page.goto('/login')
  }
  await setLocaleCookie(page)
  await page.reload()
  await page.getByTestId('login-email').fill(email)
  await page.getByTestId('login-password').fill(password)
  await page.getByTestId('login-submit').click()
  await expect(page).not.toHaveURL(/\/login/)
}

export async function gotoUsers(page: Page): Promise<void> {
  await setLocaleCookie(page)
  await page.goto('/system/users')
  await expect(page.getByTestId('users-table')).toBeVisible()
}

export function toastViewport(page: Page): Locator {
  // USelectMenu 的 listbox 也带 data-slot="viewport"；用量标 ol 区分 toast 视口。
  return page.locator('ol[data-slot="viewport"]')
}

export async function expectToast(page: Page, text: string | RegExp): Promise<void> {
  await expect(toastViewport(page).getByText(text)).toBeVisible()
}

export async function gotoRoles(page: Page): Promise<void> {
  await setLocaleCookie(page)
  await page.goto('/system/roles')
  await expect(page.getByTestId('roles-table')).toBeVisible()
}

/** 在角色页按关键字搜索并等待 URL 同步。 */
export async function searchRoles(page: Page, keyword: string): Promise<void> {
  const search = page.getByRole('textbox', { name: '搜索' })
  await search.fill(keyword)
  await expect.poll(() => new URL(page.url()).searchParams.get('quick_search')).toBe(keyword)
}

export async function gotoPermissions(page: Page): Promise<void> {
  await setLocaleCookie(page)
  await page.goto('/system/permissions')
  await expect(page.getByTestId('permissions-table')).toBeVisible()
}

/** 在权限页按关键字搜索并等待 URL 同步。 */
export async function searchPermissions(page: Page, keyword: string): Promise<void> {
  const search = page.getByRole('textbox', { name: '搜索' })
  await search.fill(keyword)
  await expect.poll(() => new URL(page.url()).searchParams.get('quick_search')).toBe(keyword)
}

export async function gotoMenus(page: Page): Promise<void> {
  await setLocaleCookie(page)
  await page.goto('/system/menus')
  await expect(page.getByTestId('menus-table')).toBeVisible()
}

export async function gotoOperationLogs(page: Page): Promise<void> {
  await setLocaleCookie(page)
  await page.goto('/system/operation-logs')
  await expect(page.getByTestId('operation-logs-table')).toBeVisible()
}

export async function gotoHome(page: Page): Promise<void> {
  await setLocaleCookie(page)
  await page.goto('/home')
  await expect(page.getByTestId('home-stat-logins1w')).toBeVisible()
}

/** 在菜单页按关键字搜索并等待 URL 同步。 */
export async function searchMenus(page: Page, keyword: string): Promise<void> {
  const search = page.getByRole('textbox', { name: '搜索' })
  await search.fill(keyword)
  await expect.poll(() => new URL(page.url()).searchParams.get('quick_search')).toBe(keyword)
}

export async function gotoUserInfo(page: Page): Promise<void> {
  await setLocaleCookie(page)
  await page.goto('/routine/user-info')
  await expect(page.getByRole('button', { name: '保存资料' })).toBeVisible()
}
