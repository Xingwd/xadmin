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

    test('should offer directory as a menu type', async ({ page }) => {
        const menuPage = new MenuPage(page)
        await menuPage.addButton.click()
        await expect(menuPage.dialog).toBeVisible()

        // 目录类型可选，且默认选中目录时不显示链接地址
        await expect(menuPage.dialog.getByText('目录', { exact: true })).toBeVisible()
        await expect(menuPage.dialog.getByText('选项卡', { exact: true })).toBeVisible()
        await expect(menuPage.dialog).not.toContainText('链接地址')
    })

    test('should show error when menu code duplicates', async ({ page }) => {
        const menuPage = new MenuPage(page)
        await menuPage.addButton.click()
        await expect(menuPage.dialog).toBeVisible()

        const form = menuPage.dialog.locator('.xa-Add-form')
        await form.locator('.el-form-item').filter({ hasText: '标题' }).locator('input').fill('重复菜单')
        await form.locator('.el-form-item').filter({ hasText: '标识' }).locator('input').first().fill('system')
        await menuPage.saveButton.click()

        await expect(page.locator('.el-notification')).toContainText('Menu code already exists', { timeout: 5000 })
    })

    test('should refresh menu table', async ({ page }) => {
        const menuPage = new MenuPage(page)

        await menuPage.refreshButton.click()
        await expect(menuPage.table).toBeVisible()
    })
})
