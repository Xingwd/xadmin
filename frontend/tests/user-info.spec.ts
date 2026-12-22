import { expect, test, type Browser, type Page } from '@playwright/test'
import { request as playwrightRequest } from '@playwright/test'
import {
  BASE_URL,
  createPrivateUser,
  deleteTestUser,
  deleteTestUserLogs,
  superuserApi,
  uniqueSuffix,
  userApi,
} from './helpers/api'
import { expectToast, gotoUserInfo, login } from './helpers/shell'

async function apiLoginStatus(email: string, password: string): Promise<number> {
  const context = await playwrightRequest.newContext({ baseURL: BASE_URL })
  try {
    const response = await context.post('/api/v1/login/access-token', {
      form: { username: email, password },
    })
    return response.status()
  }
  finally {
    await context.dispose()
  }
}

function timelineItems(page: Page) {
  return page.getByTestId('user-info-timeline').locator('[data-slot="item"]')
}

/** 以全新浏览器上下文登录指定用户并打开个人中心。 */
async function loginAsFreshUser(
  browser: Browser,
  email: string,
  password: string,
): Promise<{ context: Awaited<ReturnType<Browser['newContext']>>, page: Page }> {
  const context = await browser.newContext({
    locale: 'zh-CN',
    storageState: { cookies: [], origins: [] },
  })
  const page = await context.newPage()
  await login(page, email, password)
  await gotoUserInfo(page)
  return { context, page }
}

test.describe('个人中心', () => {
  test('展示当前用户资料与本人操作日志时间线', async ({ browser }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    try {
      const { context, page } = await loginAsFreshUser(browser, user.email, user.password)
      try {
        await expect(page.getByTestId('user-info-summary-email-value')).toHaveText(user.email)
        await expect(page.getByTestId('user-info-summary-full-name')).toHaveText(user.full_name ?? '—')
        await expect(page.getByLabel('邮箱')).toHaveValue(user.email)
        await expect(page.getByLabel('姓名', { exact: true })).toHaveValue(user.full_name ?? '')

        // 登录本身会写一条审计日志，时间线里能看到
        await expect(timelineItems(page).first()).toBeVisible()
        await expect(page.getByTestId('user-info-timeline')).toContainText('登录')
      }
      finally {
        await context.close()
      }
    }
    finally {
      await deleteTestUserLogs(api, user.email)
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('修改资料后保存并立即生效', async ({ browser }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    const newName = `Renamed ${uniqueSuffix()}`
    const newEmail = `renamed_${uniqueSuffix()}@example.com`
    try {
      const { context, page } = await loginAsFreshUser(browser, user.email, user.password)
      try {
        await page.getByLabel('姓名', { exact: true }).fill(newName)
        await page.getByLabel('邮箱').fill(newEmail)
        await page.getByRole('button', { name: '保存资料' }).click()
        await expectToast(page, '资料已更新')

        // 立即生效：摘要与顶栏用户标签更新
        await expect(page.getByTestId('user-info-summary-full-name')).toHaveText(newName)
        await expect(page.getByTestId('user-info-summary-email-value')).toHaveText(newEmail)
        await expect(page.getByTestId('user-menu')).toContainText(newName)

        // 刷新后仍保持
        await page.reload()
        await expect(page.getByTestId('user-info-summary-full-name')).toHaveText(newName)
        await expect(page.getByLabel('邮箱')).toHaveValue(newEmail)

        // 新邮箱可用于登录
        expect(await apiLoginStatus(newEmail, user.password)).toBe(200)
      }
      finally {
        await context.close()
      }
    }
    finally {
      await deleteTestUserLogs(api, user.email)
      await deleteTestUserLogs(api, newEmail)
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('当前密码错误时拒绝并给出明确提示', async ({ browser }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    try {
      const { context, page } = await loginAsFreshUser(browser, user.email, user.password)
      try {
        await page.getByLabel('当前密码').fill('wrongpassword')
        await page.getByLabel('新密码', { exact: true }).fill('newpassword123')
        await page.getByLabel('确认新密码').fill('newpassword123')
        await page.getByRole('button', { name: '修改密码' }).click()

        await expect(page.getByRole('alert').filter({ hasText: '当前密码错误' })).toBeVisible()
        // 旧密码仍有效，新密码不生效
        expect(await apiLoginStatus(user.email, user.password)).toBe(200)
        expect(await apiLoginStatus(user.email, 'newpassword123')).toBe(400)
      }
      finally {
        await context.close()
      }
    }
    finally {
      await deleteTestUserLogs(api, user.email)
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('改密成功后旧密码失效，可用新密码登录', async ({ browser }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    const newPassword = `newpass_${uniqueSuffix()}`
    try {
      const { context, page } = await loginAsFreshUser(browser, user.email, user.password)
      try {
        await page.getByLabel('当前密码').fill(user.password)
        await page.getByLabel('新密码', { exact: true }).fill(newPassword)
        await page.getByLabel('确认新密码').fill(newPassword)
        await page.getByRole('button', { name: '修改密码' }).click()
        await expectToast(page, '密码已修改')

        // 旧密码失效，新密码可用
        expect(await apiLoginStatus(user.email, user.password)).toBe(400)
        expect(await apiLoginStatus(user.email, newPassword)).toBe(200)

        // 用新密码走界面登录
        const fresh = await loginAsFreshUser(browser, user.email, newPassword)
        try {
          await expect(fresh.page.getByTestId('user-info-summary-email-value')).toHaveText(user.email)
        }
        finally {
          await fresh.context.close()
        }
        const actorApi = await userApi(user.email, newPassword)
        await actorApi.dispose()
      }
      finally {
        await context.close()
      }
    }
    finally {
      await deleteTestUserLogs(api, user.email)
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('新密码与确认不一致时不提交', async ({ browser }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    try {
      const { context, page } = await loginAsFreshUser(browser, user.email, user.password)
      try {
        await page.getByLabel('当前密码').fill(user.password)
        await page.getByLabel('新密码', { exact: true }).fill('newpassword123')
        await page.getByLabel('确认新密码').fill('mismatch123')
        await page.getByRole('button', { name: '修改密码' }).click()

        await expect(page.getByText('两次输入的密码不一致')).toBeVisible()
        expect(await apiLoginStatus(user.email, user.password)).toBe(200)
        expect(await apiLoginStatus(user.email, 'newpassword123')).toBe(400)
      }
      finally {
        await context.close()
      }
    }
    finally {
      await deleteTestUserLogs(api, user.email)
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('本人操作日志分页与每页条数', async ({ browser }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    try {
      const actorApi = await userApi(user.email, user.password)
      // 登录 1 条 + 修改资料 11 条 = 12 条；页面登录再写 1 条，共 13 条
      for (let index = 0; index < 11; index++) {
        const response = await actorApi.patch('/api/v1/users/me', {
          data: { full_name: `Log ${index}` },
        })
        expect(response.ok()).toBeTruthy()
      }
      await actorApi.dispose()

      const { context, page } = await loginAsFreshUser(browser, user.email, user.password)
      try {
        await expect(timelineItems(page)).toHaveCount(10)

        await page.getByRole('button', { name: '下一页' }).click()
        await expect(page).toHaveURL(/page=2/)
        await expect(timelineItems(page)).toHaveCount(3)

        await page.getByTestId('user-info-page-size').click()
        await page.getByRole('option', { name: '每页 20 条' }).click()
        await expect(page).toHaveURL(/limit=20/)
        await expect(page).not.toHaveURL(/page=/)
        await expect(timelineItems(page)).toHaveCount(13)
      }
      finally {
        await context.close()
      }
    }
    finally {
      await deleteTestUserLogs(api, user.email)
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })

  test('操作日志为空时显示空态', async ({ browser }) => {
    const api = await superuserApi()
    const user = await createPrivateUser()
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await login(page, user.email, user.password)
      await page.route('**/api/v1/users/operation-logs**', (route) => {
        void route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ data: [], count: 0 }),
        })
      })
      await gotoUserInfo(page)
      await expect(page.getByTestId('user-info-logs-empty')).toBeVisible()
    }
    finally {
      await page.unroute('**/api/v1/users/operation-logs**')
      await context.close()
      await deleteTestUserLogs(api, user.email)
      await deleteTestUser(api, user.id)
      await api.dispose()
    }
  })
})
