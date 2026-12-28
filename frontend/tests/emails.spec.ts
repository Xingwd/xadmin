import { expect, test } from './fixtures'
import { firstSuperuser, firstSuperuserPassword } from './config'
import { waitForEmailHtml } from './utils/mailpit'
import { randomEmail, randomPassword } from './utils/random'
import { logInUser } from './utils/user'

test.use({ storageState: { cookies: [], origins: [] } })

test('admin creating a user sends the new account email to Mailpit', async ({
  page,
  request,
  createdUsers,
}) => {
  const email = randomEmail()
  const password = randomPassword()
  createdUsers.push(email)

  await logInUser(page, firstSuperuser, firstSuperuserPassword)
  await page.goto('/system/users')
  await page.getByRole('button', { name: '新增用户' }).click()
  await page.getByPlaceholder('邮箱').fill(email)
  await page.getByPlaceholder('设置密码').first().fill(password)
  await page.getByPlaceholder('设置密码').last().fill(password)
  await page.getByLabel('启用账号').check()
  await page.getByRole('button', { name: '保存' }).click()

  await expect(page.getByRole('dialog')).not.toBeVisible()

  const emailHtml = await waitForEmailHtml({ request, query: `to:${email}` })
  expect(emailHtml).toContain(email)
  expect(emailHtml).toContain(password)
})
