import { test, expect } from '@playwright/test'
import { MenuPage } from './pages/menu.page'

test.describe('Menu Management', () => {
    test.beforeEach(async ({ page }) => {
        const menuPage = new MenuPage(page)
        await menuPage.goto()
    })

    test('should display menu table and seeded menus', async ({ page }) => {
        const menuPage = new MenuPage(page)

        await expect(menuPage.table).toBeVisible()
        await expect(menuPage.addButton).toBeVisible()
        await expect(page.locator('.xa-data-table')).toContainText('系统管理')
        await expect(page.locator('.xa-data-table')).toContainText('目录')
    })

    test('should add a new menu', async ({ page }) => {
        const menuPage = new MenuPage(page)
        const code = `test.menu_${Date.now()}`

        await menuPage.addMenu('测试菜单', code)
        await expect(menuPage.dialog).not.toBeVisible()

        await menuPage.search(code)
        await expect(page.locator('.xa-data-table')).toContainText(code)
    })

    test('should refresh menu table', async ({ page }) => {
        const menuPage = new MenuPage(page)

        await menuPage.refreshButton.click()
        await expect(menuPage.table).toBeVisible()
    })
})
