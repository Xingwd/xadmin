import { test, expect } from '@playwright/test'
import { PermissionPage } from './pages/permission.page'

test.describe('Permission Catalog', () => {
    test.beforeEach(async ({ page }) => {
        const permissionPage = new PermissionPage(page)
        await permissionPage.goto()
    })

    test('should list system permissions', async ({ page }) => {
        const permissionPage = new PermissionPage(page)

        await expect(permissionPage.table).toBeVisible()
        await expect(page.locator('.xa-data-table')).toContainText('system:user:read')
    })

    test('should create a UI-only permission', async ({ page }) => {
        const permissionPage = new PermissionPage(page)
        const code = `ui:test${Date.now()}:view`

        await permissionPage.addPermission(code, 'E2E 权限')
        await expect(permissionPage.dialog).not.toBeVisible()

        await permissionPage.search(code)
        await expect(page.locator('.xa-data-table')).toContainText(code)
        // 未选择菜单分组的 UI 权限显示为「未分组」而不是空白
        await expect(page.locator('.xa-data-table')).toContainText('未分组')
    })

    test('should allow editing but not deleting system permissions', async ({ page }) => {
        const permissionPage = new PermissionPage(page)
        await permissionPage.search('system:user:read')

        const row = page.locator('.xa-data-table .el-table__row').first()
        await expect(row.locator('.table-row-edit')).toHaveCount(1)
        await expect(row.locator('.table-row-delete')).toHaveCount(0)

        // 系统权限可编辑展示属性，但权限码不可修改
        await row.locator('.table-row-edit').click()
        await expect(permissionPage.dialog).toBeVisible()
        await expect(permissionPage.dialog.locator('input').first()).toBeDisabled()
    })
})
