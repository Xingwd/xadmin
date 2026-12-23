import { expect, test, type Browser, type Page } from '@playwright/test'
import { deleteTestUser, superuserApi, uniqueSuffix } from './helpers/api'
import { gotoHome, gotoUsers, setLocaleCookie } from './helpers/shell'

const COLOR_MODE_KEY = 'nuxt-color-mode'

interface Rgb {
  r: number
  g: number
  b: number
  a: number
}

async function storedPreference(page: Page): Promise<string | null> {
  return page.evaluate(key => localStorage.getItem(key), COLOR_MODE_KEY)
}

async function openColorModeSelect(page: Page) {
  await page.getByTestId('shell-color-mode').click()
}

async function chooseColorMode(page: Page, label: '系统' | '浅色' | '深色'): Promise<void> {
  await openColorModeSelect(page)
  await page.getByRole('option', { name: label, exact: true }).click()
}

async function anonymousContext(
  browser: Browser,
  colorScheme?: 'light' | 'dark' | 'no-preference',
) {
  return browser.newContext({
    locale: 'zh-CN',
    ...(colorScheme ? { colorScheme } : {}),
    storageState: { cookies: [], origins: [] },
  })
}

/** 在页面里把任意 CSS 颜色解析为 sRGB（含 alpha），并计算 WCAG 对比度。 */
function parseColorsInPage(colors: string[]) {
  const canvas = document.createElement('canvas')
  canvas.width = 1
  canvas.height = 1
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('2d context unavailable')
  return colors.map((color) => {
    ctx.fillStyle = '#000000'
    ctx.fillStyle = color
    ctx.fillRect(0, 0, 1, 1)
    const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data
    return { r: r ?? 0, g: g ?? 0, b: b ?? 0, a: (a ?? 255) / 255 }
  })
}

function luminance({ r, g, b }: Rgb): number {
  const channel = (value: number) => {
    const normalized = value / 255
    return normalized <= 0.03928 ? normalized / 12.92 : ((normalized + 0.055) / 1.055) ** 2.4
  }
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
}

function contrast(fg: Rgb, bg: Rgb): number {
  const a = luminance(fg)
  const b = luminance(bg)
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)
}

async function contrastInPage(page: Page, selector: string, root?: string): Promise<number | null> {
  const colors = await page.evaluate(({ selector, root }) => {
    const scope = root ? document.querySelector(root) : document
    const el = scope?.querySelector(selector)
    if (!el) return null
    const style = getComputedStyle(el)
    let node: Element | null = el
    let background = 'rgb(255, 255, 255)'
    while (node) {
      const candidate = getComputedStyle(node).backgroundColor
      if (candidate && candidate !== 'rgba(0, 0, 0, 0)' && candidate !== 'transparent') {
        background = candidate
        break
      }
      node = node.parentElement
    }
    return [style.color, background]
  }, { selector, root })
  if (!colors) return null
  const [fg, bg] = await page.evaluate(parseColorsInPage, colors) as [Rgb, Rgb]
  return Number(contrast(fg, bg).toFixed(2))
}

test.describe('暗色模式', () => {
  test('可在亮色 / 暗色 / 跟随系统之间切换，选择被持久化', async ({ page }) => {
    await gotoHome(page)
    const html = page.locator('html')
    const trigger = page.getByTestId('shell-color-mode')

    await openColorModeSelect(page)
    await expect(page.getByRole('option')).toHaveText(['系统', '浅色', '深色'])
    await page.keyboard.press('Escape')

    await chooseColorMode(page, '深色')
    await expect(html).toHaveClass(/\bdark\b/)
    await expect.poll(() => storedPreference(page)).toBe('dark')
    await page.reload()
    await expect(page.getByTestId('home-stat-logins1w')).toBeVisible()
    await expect(html).toHaveClass(/\bdark\b/)
    await expect(trigger).toContainText('深色')

    await chooseColorMode(page, '浅色')
    await expect(html).not.toHaveClass(/\bdark\b/)
    await expect.poll(() => storedPreference(page)).toBe('light')
    await page.reload()
    await expect(page.getByTestId('home-stat-logins1w')).toBeVisible()
    await expect(trigger).toContainText('浅色')
    await expect(html).not.toHaveClass(/\bdark\b/)

    await chooseColorMode(page, '系统')
    await expect.poll(() => storedPreference(page)).toBe('system')
    await page.emulateMedia({ colorScheme: 'dark' })
    await expect(html).toHaveClass(/\bdark\b/)
    await page.emulateMedia({ colorScheme: 'light' })
    await expect(html).not.toHaveClass(/\bdark\b/)
  })

  test('默认跟随系统，无系统偏好时回退亮色', async ({ browser }) => {
    const darkContext = await anonymousContext(browser, 'dark')
    const darkPage = await darkContext.newPage()
    try {
      await setLocaleCookie(darkPage)
      await darkPage.goto('/login')
      await expect(darkPage.locator('html')).toHaveClass(/\bdark\b/)
    }
    finally {
      await darkContext.close()
    }

    const lightContext = await anonymousContext(browser, 'light')
    const lightPage = await lightContext.newPage()
    try {
      await setLocaleCookie(lightPage)
      await lightPage.goto('/login')
      await expect(lightPage.locator('html')).not.toHaveClass(/\bdark\b/)
    }
    finally {
      await lightContext.close()
    }

    const noPreferenceContext = await anonymousContext(browser, 'no-preference')
    const noPreferencePage = await noPreferenceContext.newPage()
    try {
      await setLocaleCookie(noPreferencePage)
      await noPreferencePage.goto('/login')
      await expect(noPreferencePage.locator('html')).not.toHaveClass(/\bdark\b/)
    }
    finally {
      await noPreferenceContext.close()
    }
  })

  test('首屏在 JS 执行前即应用已存偏好，不出现亮色闪烁', async ({ browser }) => {
    async function preHydrationScheme(stored: 'dark' | 'light', system: 'dark' | 'light') {
      const context = await anonymousContext(browser, system)
      await context.addInitScript(({ key, value }: { key: string, value: string }) => {
        localStorage.setItem(key, value)
      }, { key: COLOR_MODE_KEY, value: stored })
      // 阻断应用 JS，只保留 HTML、内联 color-mode 脚本与样式表，观察水合前状态。
      await context.route('**/_nuxt/*.js', route => route.abort())
      const page = await context.newPage()
      try {
        await setLocaleCookie(page)
        await page.goto('/login', { waitUntil: 'load' })
        return await page.evaluate(() => {
          const html = document.documentElement
          return {
            hasDarkClass: html.classList.contains('dark'),
            htmlColorScheme: getComputedStyle(html).colorScheme,
          }
        })
      }
      finally {
        await context.close()
      }
    }

    const dark = await preHydrationScheme('dark', 'light')
    expect(dark.hasDarkClass).toBe(true)
    // 根元素 color-scheme 决定浏览器画布底色；为 dark 才不会先闪一帧白底。
    expect(dark.htmlColorScheme).toBe('dark')

    const light = await preHydrationScheme('light', 'dark')
    expect(light.hasDarkClass).toBe(false)
    expect(light.htmlColorScheme).toBe('light')
  })

  test('主色与中性色来自 app.config 的 Nuxt UI token 映射', async ({ page }) => {
    await gotoUsers(page)

    const palette = await page.evaluate(() => {
      const root = getComputedStyle(document.documentElement)
      return {
        primary: root.getPropertyValue('--ui-primary'),
        neutral500: root.getPropertyValue('--ui-color-neutral-500'),
      }
    })
    const [primary, blue500, neutral500, slate500] = await page.evaluate(
      parseColorsInPage,
      [palette.primary, 'oklch(62.3% 0.214 259.815)', palette.neutral500, 'oklch(55.4% 0.046 257.417)'],
    ) as [Rgb, Rgb, Rgb, Rgb]
    expect(primary).toEqual(blue500)
    expect(neutral500).toEqual(slate500)

    await chooseColorMode(page, '深色')
    const darkPrimary = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--ui-primary'))
    const [darkPrimaryRgb, blue400] = await page.evaluate(
      parseColorsInPage,
      [darkPrimary, 'oklch(70.7% 0.165 254.624)'],
    ) as [Rgb, Rgb]
    expect(darkPrimaryRgb).toEqual(blue400)
  })

  test('暗色下表格、弹窗、表单与提示可读', async ({ page, browser }) => {
    await gotoUsers(page)
    await chooseColorMode(page, '深色')
    await expect(page.locator('html')).toHaveClass(/\bdark\b/)

    // 表格（用户管理列表）
    const tableContrasts = [
      await contrastInPage(page, '[data-testid="users-table"] thead th'),
      await contrastInPage(page, '[data-testid="users-table"] tbody td'),
      await contrastInPage(page, '[data-testid="users-table"] tbody td .text-muted'),
    ]
    for (const ratio of tableContrasts) {
      expect(ratio, '暗色表格文本对比度').not.toBeNull()
      expect(ratio!).toBeGreaterThanOrEqual(4.5)
    }

    // 弹窗与表单
    await page.getByRole('button', { name: '新增' }).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog).toBeVisible()
    const formContrasts = [
      await contrastInPage(page, '[data-slot="title"]', '[role="dialog"]'),
      await contrastInPage(page, 'label', '[role="dialog"]'),
      await contrastInPage(page, 'input', '[role="dialog"]'),
    ]
    for (const ratio of formContrasts) {
      expect(ratio, '暗色弹窗/表单对比度').not.toBeNull()
      expect(ratio!).toBeGreaterThanOrEqual(4.5)
    }
    await page.keyboard.press('Escape')

    // 提示（登录失败 UAlert 与操作成功 toast）
    const context = await anonymousContext(browser, 'dark')
    const alertPage = await context.newPage()
    try {
      await setLocaleCookie(alertPage)
      await alertPage.goto('/login')
      await alertPage.getByTestId('login-email').fill('missing@example.com')
      await alertPage.getByTestId('login-password').fill('wrong-password')
      await alertPage.getByTestId('login-submit').click()
      await expect(alertPage.getByTestId('login-error')).toBeVisible()
      const alertContrast = await contrastInPage(alertPage, '[data-testid="login-error"]')
      expect(alertContrast, '暗色提示对比度').not.toBeNull()
      expect(alertContrast!).toBeGreaterThanOrEqual(4.5)
    }
    finally {
      await context.close()
    }

    await page.getByRole('button', { name: '新增' }).click()
    await expect(dialog).toBeVisible()
    const api = await superuserApi()
    const email = `color_mode_${uniqueSuffix()}@example.com`
    let createdId: string | null = null
    try {
      await dialog.getByLabel('邮箱').fill(email)
      await dialog.getByLabel('密码').fill('password123')
      await dialog.getByRole('button', { name: '保存' }).click()
      const toast = page.locator('ol[data-slot="viewport"] [data-slot="title"]').first()
      await expect(toast).toBeVisible()
      const toastContrast = await contrastInPage(page, 'ol[data-slot="viewport"] [data-slot="title"]')
      expect(toastContrast, '暗色 toast 对比度').not.toBeNull()
      expect(toastContrast!).toBeGreaterThanOrEqual(4.5)

      const list = await api.get('/api/v1/users/', { params: { quick_search: email } })
      const body = await list.json() as { data: { id: string }[] }
      createdId = body.data[0]?.id ?? null
    }
    finally {
      if (createdId) await deleteTestUser(api, createdId)
      await api.dispose()
    }
  })
})
