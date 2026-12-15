import { test, expect, request } from '@playwright/test'
import { LoginPage } from './pages/login.page'
import { firstSuperuser, firstSuperuserPassword } from './config.ts'

const API = 'http://localhost:8000/api/v1'

test.describe('Permission gating', () => {
    test.use({ storageState: { cookies: [], origins: [] } })

    test('restricted user only sees granted menus and buttons', async ({ page }) => {
        const api = await request.newContext()
        const login = await api.post(`${API}/login/access-token`, {
            form: { username: firstSuperuser, password: firstSuperuserPassword },
        })
        const token = (await login.json()).access_token
        const auth = { Authorization: `Bearer ${token}` }

        const suffix = Date.now()
        const roleCode = `e2e_role_${suffix}`
        const username = `e2e_user_${suffix}`
        const password = 'E2ePassword1!'

        const roleRes = await api.post(`${API}/roles/`, {
            headers: auth,
            data: { name: `E2E 角色 ${suffix}`, code: roleCode },
        })
        expect(roleRes.ok()).toBeTruthy()
        const role = await roleRes.json()

        const permissions = await (await api.get(`${API}/permissions/`, { headers: auth })).json()
        const userRead = permissions.data.find((p: any) => p.code === 'system:user:read')
        await api.put(`${API}/roles/${role.id}/permissions`, {
            headers: auth,
            data: { permission_ids: [userRead.id] },
        })

        const userRes = await api.post(`${API}/users/`, {
            headers: auth,
            data: { username, password },
        })
        expect(userRes.ok()).toBeTruthy()
        const user = await userRes.json()
        await api.put(`${API}/users/${user.id}/roles`, {
            headers: auth,
            data: { role_ids: [role.id] },
        })

        try {
            const loginPage = new LoginPage(page)
            await loginPage.goto()
            await loginPage.login(username, password)
            await expect(page.locator('.el-menu--vertical')).toBeVisible({ timeout: 10000 })

            // 只被授予 system:user:read 的角色应该只看到用户管理
            await expect(page.locator('.el-menu--vertical')).toContainText('用户管理')
            await expect(page.locator('.el-menu--vertical')).not.toContainText('角色管理')
            await expect(page.locator('.el-menu--vertical')).not.toContainText('菜单管理')
            await expect(page.locator('.el-menu--vertical')).not.toContainText('权限管理')

            await page.goto('/#/system/users')
            await expect(page.locator('.xa-data-table')).toBeVisible({ timeout: 10000 })

            // 没有 create/update/delete 权限，顶部新增按钮和行内编辑/删除按钮不应出现
            await expect(page.locator('.table-header .el-button--primary.table-header-operate')).toHaveCount(0)
            await expect(page.locator('.xa-data-table .table-row-edit')).toHaveCount(0)
            await expect(page.locator('.xa-data-table .table-row-delete')).toHaveCount(0)

            // 直接访问菜单/角色页面：路由未注册，显示 404
            await page.goto('/#/system/roles')
            await expect(page.locator('.stopcode')).toBeVisible({ timeout: 10000 })
        } finally {
            await api.delete(`${API}/users/${user.id}`, { headers: auth })
            await api.delete(`${API}/roles/${role.id}`, { headers: auth })
            await api.dispose()
        }
    })
})

test.describe('Route cleanup on session change', () => {
    test('previous user routes are not reachable after logging in as a restricted user', async ({ page }) => {
        const api = await request.newContext()
        const login = await api.post(`${API}/login/access-token`, {
            form: { username: firstSuperuser, password: firstSuperuserPassword },
        })
        const token = (await login.json()).access_token
        const auth = { Authorization: `Bearer ${token}` }

        const suffix = Date.now()
        const username = `e2e_switch_${suffix}`
        const password = 'E2ePassword1!'
        const roleRes = await api.post(`${API}/roles/`, {
            headers: auth,
            data: { name: `E2E 切换角色 ${suffix}`, code: `e2e_switch_role_${suffix}` },
        })
        const role = await roleRes.json()
        const permissions = await (await api.get(`${API}/permissions/`, { headers: auth })).json()
        const userRead = permissions.data.find((p: any) => p.code === 'system:user:read')
        await api.put(`${API}/roles/${role.id}/permissions`, {
            headers: auth,
            data: { permission_ids: [userRead.id] },
        })
        const userRes = await api.post(`${API}/users/`, {
            headers: auth,
            data: { username, password },
        })
        const user = await userRes.json()
        await api.put(`${API}/users/${user.id}/roles`, {
            headers: auth,
            data: { role_ids: [role.id] },
        })

        try {
            // 默认 storageState 为管理员会话
            await page.goto('/#/home')
            await expect(page.locator('.el-menu--vertical')).toContainText('系统管理', { timeout: 10000 })
            await page.evaluate(() => {
                window.location.hash = '#/system/roles'
            })
            await expect(page.locator('.xa-data-table')).toBeVisible({ timeout: 10000 })

            // 通过界面登出
            await page.locator('.user-info').click()
            await page.locator('.user-info-footer .el-button--danger').click()
            const loginPage = new LoginPage(page)
            await expect(loginPage.loginBox).toBeVisible({ timeout: 10000 })

            // 登录为只有用户查看权限的受限用户
            await loginPage.login(username, password)
            await expect(page.locator('.el-menu--vertical')).toContainText('用户管理', { timeout: 10000 })
            await expect(page.locator('.el-menu--vertical')).not.toContainText('角色管理')

            // 同一 SPA 内直接改 hash 访问旧管理员路由，应被移除并显示 404
            await page.evaluate(() => {
                window.location.hash = '#/system/roles'
            })
            await expect(page.locator('.stopcode')).toBeVisible({ timeout: 10000 })
            await expect(page.locator('.xa-data-table')).toHaveCount(0)
        } finally {
            await api.delete(`${API}/users/${user.id}`, { headers: auth })
            await api.delete(`${API}/roles/${role.id}`, { headers: auth })
            await api.dispose()
        }
    })
})
