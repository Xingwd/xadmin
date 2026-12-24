import type { APIRequestContext } from '@playwright/test'
import { expect, test } from './fixtures'
import { firstSuperuser, firstSuperuserPassword } from './config'
import {
  randomEmail,
  randomItemDescription,
  randomItemTitle,
  randomPassword,
} from './utils/random'
import { createUser, logInUser } from './utils/user'

test.use({ storageState: { cookies: [], origins: [] } })

async function superuserHeaders(request: APIRequestContext) {
  const tokenResponse = await request.post('/api/v1/login/access-token', {
    form: {
      username: firstSuperuser,
      password: firstSuperuserPassword,
    },
  })
  const { access_token } = await tokenResponse.json()
  return { Authorization: `Bearer ${access_token}` }
}

test.describe('Items page', () => {
  test.beforeEach(async ({ page, request, createdUsers }) => {
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)
    await createUser(request, { email, password })
    await logInUser(page, email, password)
    await page.goto('/items')
  })

  test('shows the page heading, description and Add Item button', async ({
    page,
  }) => {
    await expect(page.getByRole('heading', { name: '条目' })).toBeVisible()
    await expect(page.getByText('创建并管理你的条目')).toBeVisible()
    await expect(page.getByRole('button', { name: '新增条目' })).toBeVisible()
  })

  test('shows the empty state when there are no items', async ({ page }) => {
    await expect(page.getByText('还没有任何条目')).toBeVisible()
    await expect(page.getByText('点击“新增条目”开始创建')).toBeVisible()
  })

  test('creates an item with title and description', async ({ page }) => {
    const title = randomItemTitle()
    const description = randomItemDescription()

    await page.getByRole('button', { name: '新增条目' }).click()
    await expect(page.getByRole('dialog')).toBeVisible()
    await page.getByLabel('标题').fill(title)
    await page.getByLabel('描述').fill(description)
    await page.getByRole('button', { name: '保存' }).click()

    await expect(page.getByText('条目创建成功', { exact: true })).toBeVisible()
    await expect(page.getByRole('dialog')).not.toBeVisible()
    const row = page.getByRole('row').filter({ hasText: title })
    await expect(row).toBeVisible()
    await expect(row).toContainText(description)
  })

  test('creates an item with only required fields', async ({ page }) => {
    const title = randomItemTitle()

    await page.getByRole('button', { name: '新增条目' }).click()
    await page.getByLabel('标题').fill(title)
    await page.getByRole('button', { name: '保存' }).click()

    await expect(page.getByText('条目创建成功', { exact: true })).toBeVisible()
    await expect(page.getByRole('row').filter({ hasText: title })).toBeVisible()
  })

  test('cancel closes the creation dialog without creating', async ({
    page,
  }) => {
    await page.getByRole('button', { name: '新增条目' }).click()
    await page.getByLabel('标题').fill('应该被取消')
    await page.getByRole('button', { name: '取消' }).click()

    await expect(page.getByRole('dialog')).not.toBeVisible()
    await expect(page.getByText('应该被取消')).not.toBeVisible()
  })

  test('title is required', async ({ page }) => {
    await page.getByRole('button', { name: '新增条目' }).click()
    await page.getByLabel('标题').fill('')
    await page.getByLabel('标题').blur()

    await expect(page.getByText('请输入标题')).toBeVisible()
  })
})

test.describe('Items edit and delete', () => {
  test.beforeEach(async ({ page, request, createdUsers }) => {
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)
    await createUser(request, { email, password })
    await logInUser(page, email, password)
    await page.goto('/items')
  })

  test('edits an item successfully', async ({ page }) => {
    const title = randomItemTitle()
    const updatedTitle = randomItemTitle()

    await page.getByRole('button', { name: '新增条目' }).click()
    await page.getByLabel('标题').fill(title)
    await page.getByRole('button', { name: '保存' }).click()
    await expect(page.getByRole('dialog')).not.toBeVisible()

    const row = page.getByRole('row').filter({ hasText: title })
    await expect(row).toBeVisible()
    await row.getByRole('button', { name: '操作' }).click()
    await page.getByRole('menuitem', { name: '编辑条目' }).click()

    await page.getByLabel('标题').fill(updatedTitle)
    await page.getByRole('button', { name: '保存' }).click()

    await expect(page.getByText('条目更新成功', { exact: true })).toBeVisible()
    await expect(
      page.getByRole('row').filter({ hasText: updatedTitle }),
    ).toBeVisible()
    await expect(page.getByText(title)).not.toBeVisible()
  })

  test('deletes an item successfully', async ({ page }) => {
    const title = randomItemTitle()

    await page.getByRole('button', { name: '新增条目' }).click()
    await page.getByLabel('标题').fill(title)
    await page.getByRole('button', { name: '保存' }).click()
    await expect(page.getByRole('dialog')).not.toBeVisible()

    const row = page.getByRole('row').filter({ hasText: title })
    await expect(row).toBeVisible()
    await row.getByRole('button', { name: '操作' }).click()
    await page.getByRole('menuitem', { name: '删除条目' }).click()

    await page.getByRole('button', { name: '删除', exact: true }).click()

    await expect(page.getByText('条目删除成功', { exact: true })).toBeVisible()
    await expect(page.getByText(title)).not.toBeVisible()
  })
})

test.describe('Items visibility across users', () => {
  test('superuser sees items owned by other users', async ({
    page,
    request,
    createdUsers,
  }) => {
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)
    const owner = await createUser(request, { email, password })

    const tokenResponse = await request.post('/api/v1/login/access-token', {
      form: { username: email, password },
    })
    const { access_token } = await tokenResponse.json()
    const title = randomItemTitle()
    await request.post('/api/v1/items/', {
      headers: { Authorization: `Bearer ${access_token}` },
      data: { title },
    })

    await logInUser(page, firstSuperuser, firstSuperuserPassword)
    await page.goto('/items')
    await expect(page.getByRole('row').filter({ hasText: title })).toBeVisible()
    expect(owner.id).toBeTruthy()
  })
})

test.describe('Items loading and error states', () => {
  test('shows a loading indicator while items are loading', async ({ page }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)
    const headers = await superuserHeaders(page.request)
    const existing = await page.request.get('/api/v1/items/', {
      headers,
      params: { skip: 0, limit: 1 },
    })
    expect(existing.ok()).toBeTruthy()

    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    await page.route('**/api/v1/items/**', async (route) => {
      await gate
      await route.continue()
    })

    await page.goto('/items')
    await expect(page.getByTestId('items-loading')).toBeVisible()
    release()
    await expect(page.getByTestId('items-loading')).not.toBeVisible()
  })

  test('shows an error state with retry when loading fails', async ({
    page,
  }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)

    let fail = true
    await page.route('**/api/v1/items/**', async (route) => {
      if (fail) {
        fail = false
        await route.fulfill({
          status: 500,
          contentType: 'application/json',
          body: JSON.stringify({ detail: 'boom' }),
        })
        return
      }
      await route.continue()
    })

    await page.goto('/items')
    await expect(page.getByTestId('items-error')).toBeVisible()
    await expect(page.getByText('加载条目失败')).toBeVisible()

    await page.getByRole('button', { name: '重试' }).click()
    await expect(page.getByTestId('items-error')).not.toBeVisible()
    await expect(page.getByRole('button', { name: '新增条目' })).toBeVisible()
  })
})
