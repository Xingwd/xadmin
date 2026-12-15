import { Page, Locator, expect } from '@playwright/test'

export class MenuPage {
    readonly page: Page
    readonly addButton: Locator
    readonly deleteButton: Locator
    readonly refreshButton: Locator
    readonly quickSearchInput: Locator
    readonly dialog: Locator
    readonly dialogTitle: Locator
    readonly saveButton: Locator
    readonly table: Locator
    readonly tableRows: Locator

    constructor(page: Page) {
        this.page = page
        this.refreshButton = page.locator('.table-header .el-button--info.table-header-operate')
        this.addButton = page.locator('.table-header .el-button--primary.table-header-operate').first()
        this.deleteButton = page.locator('.table-header .el-button--danger.table-header-operate')
        this.quickSearchInput = page.locator('.quick-search input')
        this.dialog = page.locator('.xa-operate-dialog')
        this.dialogTitle = page.locator('.xa-operate-dialog .title')
        this.saveButton = page.locator('.xa-operate-dialog .el-dialog__footer .el-button--primary')
        this.table = page.locator('.xa-data-table')
        this.tableRows = page.locator('.xa-data-table .el-table__row')
    }

    async goto() {
        await this.page.goto('/#/system/menus')
        await expect(this.table).toBeVisible()
    }

    async addMenu(title: string, code: string) {
        await this.addButton.click()
        await expect(this.dialog).toBeVisible()
        await expect(this.dialogTitle).toContainText('添加')

        const form = this.dialog.locator('.xa-Add-form')
        await form.locator('.el-form-item').filter({ hasText: '标题' }).locator('input').fill(title)
        await form.locator('.el-form-item').filter({ hasText: '标识' }).locator('input').first().fill(code)
        await this.saveButton.click()
    }

    async search(query: string) {
        await this.quickSearchInput.fill(query)
        await this.page.waitForTimeout(900)
    }
}
