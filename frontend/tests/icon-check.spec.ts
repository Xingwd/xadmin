import { test, expect } from '@playwright/test'

test('font awesome icons load in sidebar', async ({ page }) => {
    const failed: string[] = []
    page.on('response', (res) => {
        if (res.url().includes('fontawesome') && res.status() >= 400) {
            failed.push(`${res.status()} ${res.url()}`)
        }
    })
    await page.goto('/#/home')
    await expect(page.locator('.el-menu--vertical')).toContainText('系统管理', { timeout: 10000 })
    const loaded = await page.evaluate(async () => {
        await document.fonts.ready
        return document.fonts.check('16px FontAwesome')
    })
    expect(loaded).toBe(true)
    expect(failed).toEqual([])
    const gears = await page.locator('.el-menu--vertical .fa-gear, .el-menu--vertical .fa-cogs').count()
    expect(gears).toBeGreaterThan(0)
})
