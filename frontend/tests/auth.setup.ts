import { expect, test as setup } from '@playwright/test'
import { FIRST_SUPERUSER, FIRST_SUPERUSER_PASSWORD } from './helpers/api'
import { login } from './helpers/shell'

const authFile = 'playwright/.auth/user.json'

setup('authenticate as superuser', async ({ page }) => {
  await login(page, FIRST_SUPERUSER, FIRST_SUPERUSER_PASSWORD)
  await expect(page).toHaveURL(/\/(home|system)/)
  await page.context().storageState({ path: authFile })
})
