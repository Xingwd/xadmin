import { test, expect } from '@playwright/test'

test('sidebar menus render their icons', async ({ page }) => {
    await page.goto('/#/home')
    const menu = page.locator('.el-menu--vertical')
    await expect(menu).toContainText('系统管理', { timeout: 10000 })

    // 菜单项应渲染图标元素（包含 Font Awesome 的目录图标）
    await expect(menu.locator('.fa-gear, .fa-cogs').first()).toBeVisible()
    expect(await menu.locator('.icon').count()).toBeGreaterThan(0)
})
