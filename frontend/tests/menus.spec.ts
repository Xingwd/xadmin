import type { APIRequestContext } from '@playwright/test'
import { expect, test } from './fixtures'
import { firstSuperuser, firstSuperuserPassword } from './config'
import { randomEmail, randomPassword } from './utils/random'
import { createUser, getSuperuserHeaders, logInUser } from './utils/user'

test.use({ storageState: { cookies: [], origins: [] } })

const randomSuffix = () => Math.random().toString(36).substring(2, 10)

async function deleteMenusByCode(request: APIRequestContext, codes: string[]) {
  if (codes.length === 0) return
  const headers = await getSuperuserHeaders(request)
  const response = await request.get('/api/v1/menus/', { headers })
  if (!response.ok()) return
  const { data } = (await response.json()) as {
    data: { id: string; code: string; children?: { id: string; code: string }[] }[]
  }
  const flat: { id: string; code: string }[] = []
  const walk = (nodes: { id: string; code: string; children?: { id: string; code: string }[] }[]) => {
    for (const node of nodes) {
      flat.push(node)
      if (node.children) walk(node.children)
    }
  }
  walk(data)
  // Delete children before parents so the delete order is predictable.
  for (const menu of [...flat].reverse()) {
    if (codes.includes(menu.code)) {
      await request.delete(`/api/v1/menus/${menu.id}`, { headers })
    }
  }
}

async function openCreateMenuModal(page: import('@playwright/test').Page) {
  await page.getByTestId('menu-add-button').click()
  await expect(page.getByRole('dialog', { name: '新增菜单' })).toBeVisible()
}

test.describe('Menu management page (superuser)', () => {
  test.beforeEach(async ({ page }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)
    await page.goto('/system/menus')
  })

  test('shows heading, toolbar and the seeded menu tree', async ({ page }) => {
    await expect(page.getByRole('heading', { name: '菜单管理', exact: true })).toBeVisible()
    await expect(page.getByTestId('menu-add-button')).toBeVisible()
    await expect(page.getByTestId('menu-search-input')).toBeVisible()
    await expect(page.getByTestId('menu-toggle-expand-button')).toBeVisible()
    await expect(page.getByRole('row').filter({ hasText: '系统管理' })).toBeVisible()
    await expect(page.getByTestId('menu-title-system.menus')).toBeVisible()
    await expect(page.getByTestId('menu-icon-system.menus')).toBeVisible()
  })

  test('collapses and expands the tree', async ({ page }) => {
    await expect(page.getByTestId('menu-title-system.menus')).toBeVisible()
    await page.getByTestId('menu-toggle-expand-button').click()
    await expect(page.getByTestId('menu-title-system.menus')).toHaveCount(0)
    await page.getByTestId('menu-toggle-expand-button').click()
    await expect(page.getByTestId('menu-title-system.menus')).toBeVisible()
  })

  test('creates a directory and a child tab menu', async ({ page, request }) => {
    const suffix = randomSuffix()
    const dirCode = `test.dir_${suffix}`
    const tabCode = `test.tab_${suffix}`
    try {
      // 新增目录
      await openCreateMenuModal(page)
      await page.getByTestId('menu-title-input').fill(`测试目录${suffix}`)
      await page.getByTestId('menu-code-input').fill(dirCode)
      await page.getByTestId('menu-path-input').fill(`test-dir-${suffix}`)
      await page.getByTestId('menu-save-button').click()

      await expect(page.getByText('菜单创建成功', { exact: true })).toBeVisible()
      await expect(page.getByRole('dialog', { name: /新增菜单|编辑菜单/ })).toHaveCount(0)
      await expect(page.getByTestId(`menu-title-${dirCode}`)).toBeVisible()

      // 选择图标
      await openCreateMenuModal(page)
      await page.getByTestId('menu-title-input').fill(`测试菜单${suffix}`)
      await page.getByTestId('menu-code-input').fill(tabCode)
      await page.getByTestId('menu-type-select').click()
      await page.getByRole('option', { name: '选项卡', exact: true }).click()
      await page.getByTestId('menu-path-input').fill(`test/tab-${suffix}`)
      // 逻辑组件名留空时由后端默认等于 code；选一个图标使图标列可验证
      await page.getByTestId('menu-icon-picker-button').click()
      await page.getByTestId('menu-icon-search-input').fill('star')
      await page.getByRole('button', { name: 'i-lucide-star', exact: true }).click()
      // 父级选择树形目录
      await page.getByTestId('menu-parent-picker-button').click()
      await page.getByTestId('menu-parent-picker').getByText(`测试目录${suffix} (${dirCode})`).click()
      await page.getByTestId('menu-save-button').click()

      // 第二次连续保存时页面上可能同时存在两条“菜单创建成功”toast，
      // 这里改为断言弹窗关闭与子菜单行出现，避免 strict mode 冲突。
      await expect(page.getByRole('dialog', { name: /新增菜单|编辑菜单/ })).toHaveCount(0)
      const row = page.getByTestId(`menu-title-${tabCode}`).locator('xpath=ancestor::tr')
      await expect(page.getByTestId(`menu-title-${tabCode}`)).toBeVisible()
      await expect(row).toContainText('选项卡')
      await expect(page.getByTestId(`menu-icon-${tabCode}`)).toBeVisible()
      // 逻辑组件名留空时默认等于菜单标识（表格组件列）
      await expect(row.locator('code').first()).toHaveText(tabCode)
    } finally {
      await deleteMenusByCode(request, [tabCode, dirCode])
    }
  })

  test('creates an iframe menu without a component', async ({ page, request }) => {
    const suffix = randomSuffix()
    const code = `test.iframe_${suffix}`
    try {
      await openCreateMenuModal(page)
      await page.getByTestId('menu-title-input').fill(`内嵌页面${suffix}`)
      await page.getByTestId('menu-code-input').fill(code)
      await page.getByTestId('menu-type-select').click()
      await page.getByRole('option', { name: 'Iframe', exact: true }).click()
      await page.getByTestId('menu-path-input').fill(`test/iframe-${suffix}`)
      await page.getByTestId('menu-url-input').fill('https://example.com/embed')
      await page.getByTestId('menu-save-button').click()

      await expect(page.getByText('菜单创建成功', { exact: true })).toBeVisible()
      const row = page.getByTestId(`menu-title-${code}`).locator('xpath=ancestor::tr')
      await expect(row).toContainText('Iframe')
      await expect(row).toContainText(`test/iframe-${suffix}`)
      // iframe 没有逻辑组件名
      await expect(row.locator('code')).toHaveCount(1)
    } finally {
      await deleteMenusByCode(request, [code])
    }
  })

  test('creates a link menu without a component and opens it externally', async ({
    page,
    request,
  }) => {
    const suffix = randomSuffix()
    const code = `test.link_${suffix}`
    const title = `外链菜单${suffix}`
    try {
      await openCreateMenuModal(page)
      await page.getByTestId('menu-title-input').fill(title)
      await page.getByTestId('menu-code-input').fill(code)
      await page.getByTestId('menu-type-select').click()
      await page.getByRole('option', { name: '站外链接', exact: true }).click()
      await page.getByTestId('menu-url-input').fill('https://example.com/docs')
      await page.getByTestId('menu-save-button').click()

      await expect(page.getByText('菜单创建成功', { exact: true })).toBeVisible()
      const row = page.getByTestId(`menu-title-${code}`).locator('xpath=ancestor::tr')
      await expect(row).toContainText('站外链接')
      await expect(row.locator('code')).toHaveCount(1)

      // 刷新后侧边栏出现该外链，且以新窗口方式指向外部地址
      await page.reload()
      const nav = page.getByRole('navigation', { name: '主导航' })
      const link = nav.getByRole('link', { name: title, exact: true })
      await expect(link).toBeVisible()
      await expect(link).toHaveAttribute('href', 'https://example.com/docs')
    } finally {
      await deleteMenusByCode(request, [code])
    }
  })

  test('edits a menu, changes its icon and visibility permission', async ({
    page,
    request,
  }) => {
    const suffix = randomSuffix()
    const code = `test.edit_${suffix}`
    const updatedTitle = `已编辑菜单${suffix}`
    try {
      await openCreateMenuModal(page)
      await page.getByTestId('menu-title-input').fill(`待编辑菜单${suffix}`)
      await page.getByTestId('menu-code-input').fill(code)
      await page.getByTestId('menu-save-button').click()
      await expect(page.getByRole('dialog', { name: /新增菜单|编辑菜单/ })).toHaveCount(0)

      const row = page.getByTestId(`menu-title-${code}`).locator('xpath=ancestor::tr')
      await row.getByTestId(`menu-actions-${code}`).click()
      await page.getByRole('menuitem', { name: '编辑菜单' }).click()
      await expect(page.getByRole('dialog', { name: '编辑菜单' })).toBeVisible()

      await page.getByTestId('menu-title-input').fill(updatedTitle)
      await page.getByTestId('menu-icon-picker-button').click()
      await page.getByTestId('menu-icon-search-input').fill('folder')
      await page.getByRole('button', { name: 'i-lucide-folder', exact: true }).click()
      await page.getByTestId('menu-visibility-select').click()
      await page.getByRole('option', { name: '查看角色 (system:role:read)', exact: true }).click()
      await page.getByTestId('menu-weight-input').fill('55')
      await page.getByTestId('menu-save-button').click()

      await expect(page.getByText('菜单更新成功', { exact: true })).toBeVisible()
      const updatedRow = page.getByTestId(`menu-title-${code}`).locator('xpath=ancestor::tr')
      await expect(updatedRow).toContainText(updatedTitle)
      await expect(page.getByTestId(`menu-icon-${code}`)).toBeVisible()
      await expect(page.getByTestId(`menu-visibility-${code}`)).toHaveText('查看角色')
      await expect(page.getByTestId(`menu-weight-${code}`)).toHaveText('55')
    } finally {
      await deleteMenusByCode(request, [code])
    }
  })

  test('deletes a menu', async ({ page, request }) => {
    const suffix = randomSuffix()
    const code = `test.del_${suffix}`
    try {
      await openCreateMenuModal(page)
      await page.getByTestId('menu-title-input').fill(`待删除菜单${suffix}`)
      await page.getByTestId('menu-code-input').fill(code)
      await page.getByTestId('menu-save-button').click()
      await expect(page.getByRole('dialog', { name: /新增菜单|编辑菜单/ })).toHaveCount(0)

      const row = page.getByTestId(`menu-title-${code}`).locator('xpath=ancestor::tr')
      await row.getByTestId(`menu-actions-${code}`).click()
      await page.getByRole('menuitem', { name: '删除菜单' }).click()
      await page.getByTestId('menu-delete-confirm').click()

      await expect(page.getByText('菜单删除成功', { exact: true })).toBeVisible()
      await expect(page.getByTestId(`menu-title-${code}`)).toHaveCount(0)
    } finally {
      await deleteMenusByCode(request, [code])
    }
  })

  test('menu changes reflect in the sidebar and routes after a reload', async ({
    page,
    request,
  }) => {
    const suffix = randomSuffix()
    const code = `test.nav_${suffix}`
    const title = `导航测试${suffix}`
    try {
      // Create a directory + child pointing at the existing items view
      await openCreateMenuModal(page)
      await page.getByTestId('menu-title-input').fill(`新导航目录${suffix}`)
      await page.getByTestId('menu-code-input').fill(`test.navdir_${suffix}`)
      await page.getByTestId('menu-path-input').fill(`test-dir-${suffix}`)
      await page.getByTestId('menu-save-button').click()
      await expect(page.getByRole('dialog', { name: /新增菜单|编辑菜单/ })).toHaveCount(0)

      const headers = await getSuperuserHeaders(request)
      const list = await request.get('/api/v1/menus/', { headers })
      const { data } = (await list.json()) as {
        data: { id: string; code: string; children?: { id: string; code: string }[] }[]
      }
      const dir = data.find((node) => node.code === `test.navdir_${suffix}`)
      expect(dir).toBeTruthy()

      await request.post('/api/v1/menus/', {
        headers,
        data: {
          parent_id: dir!.id,
          code,
          title,
          menu_item_type: 'tab',
          path: `test/nav-${suffix}`,
          component: 'items',
        },
      })

      await page.reload()
      const nav = page.getByRole('navigation', { name: '主导航' })
      await expect(nav.getByText(`新导航目录${suffix}`)).toBeVisible()
      await nav.getByText(title).click()
      await expect(page).toHaveURL(new RegExp(`/test/nav-${suffix}$`))
      await expect(page.getByRole('heading', { name: '条目', exact: true })).toBeVisible()

      // Disabling the menu hides it from the sidebar and makes its route unreachable.
      const menusResponse = await request.get('/api/v1/menus/', { headers })
      const all = (await menusResponse.json()) as typeof data
      const allFlat: { id: string; code: string; children?: { id: string; code: string }[] }[] = []
      const walk = (nodes: typeof data) => {
        for (const node of nodes) {
          allFlat.push(node)
          if (node.children) walk(node.children)
        }
      }
      walk(all.data)
      const child = allFlat.find((node) => node.code === code)
      await request.put(`/api/v1/menus/${child!.id}`, {
        headers,
        data: { status: false },
      })

      await page.reload()
      await expect(nav.getByText(title)).toHaveCount(0)
      await page.goto(`/test/nav-${suffix}`)
      await expect(page.getByTestId('not-found')).toBeVisible()
    } finally {
      await deleteMenusByCode(request, [code, `test.navdir_${suffix}`])
    }
  })

  test('sorts the table by weight', async ({ page, request }) => {
    const suffix = randomSuffix()
    const heavier = `test.heavy_${suffix}`
    const lighter = `test.light_${suffix}`
    try {
      const headers = await getSuperuserHeaders(request)
      for (const [code, title, weight] of [
        [heavier, `重权重${suffix}`, 5000],
        [lighter, `轻权重${suffix}`, 1],
      ] as const) {
        const res = await request.post('/api/v1/menus/', {
          headers,
          data: { code, title, weight },
        })
        expect(res.ok()).toBeTruthy()
      }
      await page.reload()
      const heavyRow = page.getByTestId(`menu-title-${heavier}`).locator('xpath=ancestor::tr')
      const lightRow = page.getByTestId(`menu-title-${lighter}`).locator('xpath=ancestor::tr')
      const heavyBox = await heavyRow.boundingBox()
      const lightBox = await lightRow.boundingBox()
      expect(heavyBox!.y).toBeLessThan(lightBox!.y)
    } finally {
      await deleteMenusByCode(request, [heavier, lighter])
    }
  })
})

test.describe('Menu management enforcement', () => {
  test('read-only menu manager sees no add button', async ({
    page,
    request,
    createdUsers,
  }) => {
    const suffix = randomSuffix()
    const roleCode = `test_menu_readonly_${suffix}`
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)

    const headers = await getSuperuserHeaders(request)
    const optionsResponse = await request.get('/api/v1/permissions/options', { headers })
    const options = (await optionsResponse.json()) as { id: string; code: string }[]
    const readPermission = options.find((item) => item.code === 'system:menu:read')!
    const createRole = await request.post('/api/v1/roles/', {
      headers,
      data: { name: `菜单只读角色${suffix}`, code: roleCode },
    })
    const role = (await createRole.json()) as { id: string }
    await request.put(`/api/v1/roles/${role.id}/permissions`, {
      headers,
      data: { permission_ids: [readPermission.id] },
    })

    const user = await createUser(request, { email, password })
    await request.put(`/api/v1/users/${user.id}/roles`, {
      headers,
      data: { role_ids: [role.id] },
    })

    try {
      await logInUser(page, email, password)
      await page.goto('/system/menus')
      await expect(page.getByRole('heading', { name: '菜单管理', exact: true })).toBeVisible()
      await expect(page.getByTestId('menu-add-button')).toHaveCount(0)
    } finally {
      await request.delete(`/api/v1/roles/${role.id}`, { headers })
    }
  })

  test('user without permission sees no menu link and is redirected away', async ({
    page,
    request,
    createdUsers,
  }) => {
    const email = randomEmail()
    const password = randomPassword()
    createdUsers.push(email)
    await createUser(request, { email, password })

    await logInUser(page, email, password)
    await expect(
      page
        .getByRole('navigation', { name: '主导航' })
        .getByRole('link', { name: '菜单管理', exact: true }),
    ).toHaveCount(0)

    await page.goto('/system/menus')
    await page.waitForURL('/')
  })
})
