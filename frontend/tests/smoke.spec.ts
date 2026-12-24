import { expect, test } from '@playwright/test'

test('skeleton home page renders', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'XAdmin' })).toBeVisible()
})
