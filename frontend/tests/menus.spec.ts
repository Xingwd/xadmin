import { expect, test, type Page } from '@playwright/test'
import {
  createPrivateUser,
  createTestMenu,
  createTestPermission,
  createTestRole,
  deleteTestMenu,
  deleteTestPermission,
  deleteTestRole,
  deleteTestUser,
  findMenuByCode,
  grantRolePermissions,
  replaceUserRoles,
  superuserApi,
  uniqueSuffix,
} from './helpers/api'
import { expectToast, gotoMenus, login, searchMenus } from './helpers/shell'

function menuRow(page: Page, code: string) {
  return page.getByRole('row').filter({ hasText: code })
}

async function selectOption(page: Page, triggerTestId: string, optionName: string | RegExp) {
  await page.getByTestId(triggerTestId).click()
  await page.getByRole('option', { name: optionName, exact: typeof optionName === 'string' }).click()
}

async function selectIcon(page: Page, iconName: string) {
  await page.getByTestId('menu-form-icon').click()
  await page.getByPlaceholder('搜索图标名…').fill(iconName)
  await page.getByRole('option', { name: iconName, exact: true }).click()
}

test.describe('菜单管理', () => {
  test.beforeEach(async ({ page }) => {
    await gotoMenus(page)
    await expect(page.getByTestId('menus-table')).toBeVisible()
  })

  test('菜单树展示层级关系并支持折叠展开', async ({ page }) => {
    const api = await superuserApi()
    const prefix = uniqueSuffix()
    const parentCode = `e2e.tree-parent-${prefix}`
    const childCode = `e2e.tree-child-${prefix}`
    let parentId: string | null = null
    let childId: string | null = null
    try {
      const parent = await createTestMenu(api, {
        code: parentCode,
        title: `树父 ${prefix}`,
        weight: 100_000,
        menu_item_type: null,
        path: null,
      })
      parentId = parent.id
      const child = await createTestMenu(api, {
        code: childCode,
        title: `树子 ${prefix}`,
        parent_id: parent.id,
        weight: 1,
        icon: 'i-lucide-rocket',
      })
      childId = child.id

      await page.reload()
      await expect(page.getByTestId('menus-table')).toBeVisible()

      const parentCell = page.getByTestId('menus-title-cell').filter({ hasText: `树父 ${prefix}` })
      const childCell = page.getByTestId('menus-title-cell').filter({ hasText: `树子 ${prefix}` })
      await expect(parentCell).toHaveAttribute('data-depth', '0')
      await expect(childCell).toHaveAttribute('data-depth', '1')

      // 子行图标按 Iconify 名称渲染
      const childRow = menuRow(page, childCode)
      const icon = childRow.getByTestId('menus-icon')
      await expect(icon).toHaveAttribute('data-icon', 'i-lucide-rocket')
      await expect(icon.locator('span.iconify')).toHaveAttribute('class', /rocket/)

      // 折叠父节点后子节点隐藏，再展开恢复
      const toggle = page.getByTestId(`menus-toggle-${parentCode}`)
      await toggle.click()
      await expect(childCell).toHaveCount(0)
      await toggle.click()
      await expect(childCell).toBeVisible()
    }
    finally {
      if (childId) await deleteTestMenu(api, childId)
      if (parentId) await deleteTestMenu(api, parentId)
      await api.dispose()
    }
  })

  test('分页与每页条数', async ({ page }) => {
    const api = await superuserApi()
    const prefix = `page-${uniqueSuffix()}`
    const created: { id: string }[] = []
    try {
      for (let index = 0; index < 11; index++) {
        created.push(await createTestMenu(api, {
          code: `${prefix}-${String(index).padStart(2, '0')}`,
          title: `分页菜单 ${index}`,
        }))
      }
      await searchMenus(page, prefix)
      await expect(page.getByRole('row').filter({ hasText: prefix })).toHaveCount(10)

      await page.getByRole('button', { name: '下一页' }).click()
      await expect(page).toHaveURL(/page=2/)
      await expect(page.getByRole('row').filter({ hasText: prefix })).toHaveCount(1)

      await page.getByTestId('menus-page-size').click()
      await page.getByRole('option', { name: '每页 20 条' }).click()
      await expect(page).toHaveURL(/limit=20/)
      await expect(page).not.toHaveURL(/page=/)
      await expect(page.getByRole('row').filter({ hasText: prefix })).toHaveCount(11)
    }
    finally {
      for (const menu of created) await deleteTestMenu(api, menu.id)
      await api.dispose()
    }
  })

  test('新增 tab 菜单：逻辑组件名自动取 code、选择 lucide 图标并同步侧边栏', async ({ page }) => {
    const api = await superuserApi()
    const marker = uniqueSuffix()
    const code = `e2e.tab-${marker}`
    const title = `新增路由菜单 ${marker}`
    try {
      await page.getByRole('button', { name: '新增' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()

      await dialog.getByLabel('菜单名称').fill(title)
      await dialog.getByLabel('菜单标识').fill(code)
      await dialog.getByRole('radio', { name: '前端路由' }).click()
      await dialog.getByLabel('路由路径').fill(`e2e-tab-${marker}`)
      await selectIcon(page, 'i-lucide-rocket')
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '菜单已创建')
      await expect(dialog).toBeHidden()

      await searchMenus(page, code)
      const row = menuRow(page, code)
      await expect(row).toBeVisible()
      await expect(row.getByTestId('menus-type')).toHaveAttribute('data-type', 'tab')
      await expect(row.getByTestId('menus-icon')).toHaveAttribute('data-icon', 'i-lucide-rocket')

      const created = await findMenuByCode(api, code)
      expect(created).not.toBeNull()
      expect(created!.menu_item_type).toBe('tab')
      expect(created!.icon).toBe('i-lucide-rocket')

      const detail = await api.get(`/api/v1/menus/${created!.id}`)
      const body = await detail.json() as { component: string | null }
      // 逻辑组件名缺省等于菜单 code，而不是前端文件路径
      expect(body.component).toBe(code)

      // 保存后侧边栏按新结构呈现
      await expect(page.getByRole('link', { name: title })).toBeVisible()

      // 再次编辑只改标题：留空的逻辑组件名不会被清空
      await row.getByRole('button', { name: '编辑' }).click()
      const editDialog = page.getByRole('dialog')
      await expect(editDialog).toBeVisible()
      await editDialog.getByLabel('菜单名称').fill(`${title} 改名`)
      await editDialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '菜单已更新')
      await expect(editDialog).toBeHidden()
      const afterEdit = await api.get(`/api/v1/menus/${created!.id}`)
      const afterEditBody = await afterEdit.json() as { component: string | null }
      expect(afterEditBody.component).toBe(code)
    }
    finally {
      const created = await findMenuByCode(api, code)
      if (created) await deleteTestMenu(api, created.id)
      await api.dispose()
    }
  })

  test('新增 tab 菜单可指定逻辑组件名', async ({ page }) => {
    const api = await superuserApi()
    const marker = uniqueSuffix()
    const code = `e2e.tab-custom-${marker}`
    const component = `custom.component-${marker}`
    try {
      await page.getByRole('button', { name: '新增' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()
      await dialog.getByLabel('菜单名称').fill(`自定义组件菜单 ${marker}`)
      await dialog.getByLabel('菜单标识').fill(code)
      await dialog.getByRole('radio', { name: '前端路由' }).click()
      await dialog.getByLabel('路由路径').fill(`e2e-tab-custom-${marker}`)
      await dialog.getByLabel('逻辑组件名').fill(component)
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '菜单已创建')
      await expect(dialog).toBeHidden()

      const created = await findMenuByCode(api, code)
      expect(created).not.toBeNull()
      const detail = await api.get(`/api/v1/menus/${created!.id}`)
      const body = await detail.json() as { component: string | null }
      expect(body.component).toBe(component)
    }
    finally {
      const created = await findMenuByCode(api, code)
      if (created) await deleteTestMenu(api, created.id)
      await api.dispose()
    }
  })

  test('新增 iframe 与站外链接菜单', async ({ page }) => {
    const api = await superuserApi()
    const marker = uniqueSuffix()
    const iframeCode = `e2e.iframe-${marker}`
    const linkCode = `e2e.link-${marker}`
    try {
      // iframe：需要路由路径与链接地址
      await page.getByRole('button', { name: '新增' }).click()
      let dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()
      await dialog.getByLabel('菜单名称').fill(`内嵌菜单 ${marker}`)
      await dialog.getByLabel('菜单标识').fill(iframeCode)
      await dialog.getByRole('radio', { name: '内嵌页面' }).click()
      await dialog.getByLabel('路由路径').fill(`e2e-iframe-${marker}`)
      await dialog.getByLabel('链接地址').fill('https://example.com/embed')
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '菜单已创建')
      await expect(dialog).toBeHidden()

      const iframe = await findMenuByCode(api, iframeCode)
      expect(iframe).not.toBeNull()
      expect(iframe!.menu_item_type).toBe('iframe')

      // link：只需要链接地址
      await page.getByRole('button', { name: '新增' }).click()
      dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()
      await dialog.getByLabel('菜单名称').fill(`外链菜单 ${marker}`)
      await dialog.getByLabel('菜单标识').fill(linkCode)
      await dialog.getByRole('radio', { name: '站外链接' }).click()
      await dialog.getByLabel('链接地址').fill('https://example.org/docs')
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '菜单已创建')
      await expect(dialog).toBeHidden()

      const link = await findMenuByCode(api, linkCode)
      expect(link).not.toBeNull()
      expect(link!.menu_item_type).toBe('link')

      await searchMenus(page, marker)
      await expect((menuRow(page, iframeCode)).getByTestId('menus-type')).toHaveAttribute('data-type', 'iframe')
      await expect((menuRow(page, linkCode)).getByTestId('menus-type')).toHaveAttribute('data-type', 'link')
    }
    finally {
      for (const code of [iframeCode, linkCode]) {
        const created = await findMenuByCode(api, code)
        if (created) await deleteTestMenu(api, created.id)
      }
      await api.dispose()
    }
  })

  test('编辑菜单：调整父级与排序并挂载可见性权限', async ({ page }) => {
    const api = await superuserApi()
    const marker = uniqueSuffix()
    const parentCode = `e2e.edit-parent-${marker}`
    const childCode = `e2e.edit-child-${marker}`
    const parentTitle = `编辑父级 ${marker}`
    const childTitle = `编辑子级 ${marker}`
    const siblingTitle = `同级子级 ${marker}`
    let parentId: string | null = null
    let childId: string | null = null
    let siblingId: string | null = null
    try {
      const parent = await createTestMenu(api, {
        code: parentCode,
        title: parentTitle,
        menu_item_type: null,
        path: null,
      })
      parentId = parent.id
      const child = await createTestMenu(api, {
        code: childCode,
        title: childTitle,
        weight: 1,
      })
      childId = child.id
      const sibling = await createTestMenu(api, {
        code: `e2e.edit-sibling-${marker}`,
        title: siblingTitle,
        parent_id: parent.id,
        weight: 100,
      })
      siblingId = sibling.id

      await searchMenus(page, childCode)
      const row = menuRow(page, childCode)
      await row.getByRole('button', { name: '编辑' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()

      await selectOption(page, 'menu-form-parent', parentTitle)
      await dialog.getByLabel('排序').fill('200')
      await selectOption(page, 'menu-form-visibility', '查看用户')
      await dialog.getByRole('button', { name: '保存' }).click()
      await expectToast(page, '菜单已更新')
      await expect(dialog).toBeHidden()

      const updated = await findMenuByCode(api, childCode)
      expect(updated).not.toBeNull()
      expect(updated!.parent_id).toBe(parentId)
      expect(updated!.weight).toBe(200)

      const detail = await api.get(`/api/v1/menus/${childId}`)
      const body = await detail.json() as { visibility_permission_id: string | null }
      expect(body.visibility_permission_id).not.toBeNull()

      // 侧边栏按新层级与排序呈现：展开父级后子菜单排在同级之前
      const parentTrigger = page.getByRole('link', { name: parentTitle })
        .or(page.getByRole('button', { name: parentTitle }))
      await expect(parentTrigger.first()).toBeVisible()
      await parentTrigger.first().click()
      await expect(page.getByRole('link', { name: childTitle })).toBeVisible()
      await expect(page.getByRole('link', { name: siblingTitle })).toBeVisible()
      const linkTexts = await page.getByRole('complementary').getByRole('link').allTextContents()
      expect(linkTexts.findIndex(text => text.includes(childTitle)))
        .toBeLessThan(linkTexts.findIndex(text => text.includes(siblingTitle)))
    }
    finally {
      if (siblingId) await deleteTestMenu(api, siblingId)
      if (childId) await deleteTestMenu(api, childId)
      if (parentId) await deleteTestMenu(api, parentId)
      await api.dispose()
    }
  })

  test('删除菜单有确认，子菜单上移', async ({ page }) => {
    const api = await superuserApi()
    const marker = uniqueSuffix()
    const parentCode = `e2e.del-parent-${marker}`
    const childCode = `e2e.del-child-${marker}`
    const parentTitle = `待删除菜单 ${marker}`
    let parentId: string | null = null
    let childId: string | null = null
    try {
      const parent = await createTestMenu(api, {
        code: parentCode,
        title: parentTitle,
        menu_item_type: null,
        path: null,
      })
      parentId = parent.id
      const child = await createTestMenu(api, {
        code: childCode,
        title: `子菜单 ${marker}`,
        parent_id: parent.id,
      })
      childId = child.id

      await searchMenus(page, parentCode)
      const row = menuRow(page, parentCode)
      await row.getByRole('button', { name: '删除' }).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toContainText(parentTitle)
      await dialog.getByRole('button', { name: '删除' }).click()
      await expectToast(page, '菜单已删除')
      await expect(dialog).toBeHidden()
      await expect(page.getByRole('row').filter({ hasText: parentCode })).toHaveCount(0)

      expect(await findMenuByCode(api, parentCode)).toBeNull()
      const lifted = await findMenuByCode(api, childCode)
      expect(lifted).not.toBeNull()
      expect(lifted!.parent_id).toBeNull()
    }
    finally {
      if (childId) await deleteTestMenu(api, childId)
      if (parentId) await deleteTestMenu(api, parentId)
      await api.dispose()
    }
  })

  test('可见性权限生效：授权前后侧边栏随之变化', async ({ browser }) => {
    const api = await superuserApi()
    const marker = uniqueSuffix()
    const permissionCode = `ui:menuvis-${marker}:view`
    const menuCode = `e2e.vis-${marker}`
    const menuTitle = `权限菜单 ${marker}`
    const role = await createTestRole(api)
    const user = await createPrivateUser()
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    let permissionId: string | null = null
    let menuId: string | null = null
    try {
      const permission = await createTestPermission(api, {
        code: permissionCode,
        title: `查看权限菜单 ${marker}`,
      })
      permissionId = permission.id
      const menu = await createTestMenu(api, {
        code: menuCode,
        title: menuTitle,
        visibility_permission_id: permission.id,
      })
      menuId = menu.id
      await replaceUserRoles(api, user.id, [role.id])

      await login(page, user.email, user.password)
      await expect(page.getByRole('link', { name: '主页' })).toBeVisible()
      await expect(page.getByRole('link', { name: menuTitle })).toHaveCount(0)

      await grantRolePermissions(api, role.id, [permissionCode])
      await page.reload()
      await expect(page.getByRole('link', { name: menuTitle })).toBeVisible()
    }
    finally {
      await context.close()
      if (menuId) await deleteTestMenu(api, menuId)
      if (permissionId) await deleteTestPermission(api, permissionId)
      await deleteTestUser(api, user.id)
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })

  test('未授权用户看不到新增、编辑、删除按钮', async ({ browser }) => {
    const api = await superuserApi()
    const role = await createTestRole(api)
    const user = await createPrivateUser()
    const context = await browser.newContext({
      locale: 'zh-CN',
      storageState: { cookies: [], origins: [] },
    })
    const page = await context.newPage()
    try {
      await grantRolePermissions(api, role.id, ['system:menu:read'])
      await replaceUserRoles(api, user.id, [role.id])

      await login(page, user.email, user.password)
      await gotoMenus(page)

      await expect(page.getByTestId('menus-table')).toBeVisible()
      await expect(page.getByRole('button', { name: '新增' })).toHaveCount(0)
      await expect(page.getByRole('button', { name: '编辑' })).toHaveCount(0)
      await expect(page.getByRole('button', { name: '删除' })).toHaveCount(0)
    }
    finally {
      await context.close()
      await deleteTestUser(api, user.id)
      await deleteTestRole(api, role.id)
      await api.dispose()
    }
  })
})
