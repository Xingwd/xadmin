import { test as base } from '@playwright/test'
import { deleteUsersByEmail } from './utils/user'

export const test = base.extend<{ createdUsers: string[] }>({
  createdUsers: async ({ request }, use) => {
    const emails: string[] = []
    await use(emails)
    await deleteUsersByEmail(request, emails)
  },
})

export { expect } from '@playwright/test'
