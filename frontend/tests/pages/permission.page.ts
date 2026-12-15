import { Page, Locator, expect } from '@playwright/test'

export class PermissionPage {
    readonly page: Page
    readonly addButton: Locator
    readonly deleteButton: Locator
    readonly quickSearchInput: Locator
    readonly dialog: Locator
    readonly dialogTitle: Locator
    readonly saveButton: Locator
    readonly table: Locator

    constructor(page: Page) {
        this.page = page
        this.addButton = page.locator('.table-header .el-button--primary.table-header-operate').first()
        this.deleteButton = page.locator('.table-header .el-button--danger.table-header-operate')
        this.quickSearchInput = page.locator('.quick-search input')
        this.dialog = page.locator('.xa-operate-dialog')
        this.dialogTitle = page.locator('.xa-operate-dialog .title')
        this.saveButton = page.locator('.xa-operate-dialog .el-dialog__footer .el-button--primary')
        this.table = page.locator('.xa-data-table')
    }

    async goto() {
        await this.page.goto('/#/system/permissions')
        await expect(this.table).toBeVisible()
    }

    async addPermission(code: string, title: string) {
        await this.addButton.click()
        await expect(this.dialog).toBeVisible()
        await expect(this.dialogTitle).toContainText('添加')

        const form = this.dialog.locator('.xa-Add-form')
        await form.locator('.el-form-item').filter({ hasText: '权限码' }).locator('input').fill(code)
        await form.locator('.el-form-item').filter({ hasText: '名称' }).locator('input').fill(title)
        await this.saveButton.click()
    }

    async search(query: string) {
        await this.quickSearchInput.fill(query)
        await this.page.waitForTimeout(900)
    }
}
