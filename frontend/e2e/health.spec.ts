import { expect, test } from '@playwright/test'

import { expectNoHorizontalOverflow } from './mobile-overflow'

// Task 18 put `/` behind <ProtectedRoute>, so an anonymous browser is bounced
// to /login before it ever sees the health panel this test used to assert on
// directly. The authenticated version of this smoke test — sign in for real
// against the real backend, then land on / and see live health data — is
// Task 21's job (it owns the full e2e auth flow, including how a test user
// gets a verified session). This test still proves the chain that IS in
// scope here: an anonymous visit to a protected route is redirected, and the
// login screen it lands on is real, not a blank page.
test('an anonymous visit to the protected home page redirects to a working login screen', async ({ page }) => {
  await page.goto('/')

  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  await expect(page.getByLabel('Email')).toBeVisible()
  await expect(page.getByLabel('Password')).toBeVisible()
  await expectNoHorizontalOverflow(page)
})
