import { test, expect, request } from '@playwright/test'
import { firstSuperuser, firstSuperuserPassword } from './config.ts'
import { LoginPage } from './pages/login.page'
import { HomePage } from './pages/home.page'

const API = 'http://localhost:8000/api/v1'

test.describe('Stale cached token', () => {
    test.use({ storageState: { cookies: [], origins: [] } })

    test('redirects to login and clears token when cached user no longer exists', async ({ page, context }) => {
        const api = await request.newContext()
        const suLogin = await api.post(`${API}/login/access-token`, {
            form: { username: firstSuperuser, password: firstSuperuserPassword },
        })
        const suToken = (await suLogin.json()).access_token
        const auth = { Authorization: `Bearer ${suToken}` }

        const username = `stale_${Date.now()}`
        const password = 'StalePass123!'
        const created = await api.post(`${API}/users/`, {
            headers: auth,
            data: { username, password },
        })
        const userId = (await created.json()).id
        const userLogin = await api.post(`${API}/login/access-token`, {
            form: { username, password },
        })
        const staleToken = (await userLogin.json()).access_token

        // 模拟数据重置：用户不存在了，但浏览器里仍缓存着旧 token
        expect((await api.delete(`${API}/users/${userId}`, { headers: auth })).ok()).toBeTruthy()
        await api.dispose()

        await context.addInitScript((token) => {
            window.localStorage.setItem('accessToken', JSON.stringify(token))
        }, staleToken)

        await page.goto('/#/')
        const loginPage = new LoginPage(page)
        await expect(loginPage.loginBox).toBeVisible({ timeout: 10000 })
        await expect(page).toHaveURL(/#\/login/)
        expect(await page.evaluate(() => window.localStorage.getItem('accessToken'))).toBeNull()

        // 重新登录后不应因为旧的 /users/me 错误缓存再次被踢回登录页
        await loginPage.login(firstSuperuser, firstSuperuserPassword)
        const homePage = new HomePage(page)
        await expect(homePage.welcomeTitle).toBeVisible({ timeout: 10000 })
        await expect(page).not.toHaveURL(/#\/login/)
    })
})
