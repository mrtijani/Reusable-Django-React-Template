import { expect, test } from '@playwright/test'

test('the app renders live health data from the real backend', async ({ page }) => {
  await page.goto('/')

  await expect(page.getByRole('heading', { name: 'System status' })).toBeVisible()

  // Against a healthy stack every component reports up. This is the assertion
  // that proves the whole chain — browser → Vite → Django → Postgres/Redis/Celery.
  await expect(page.getByTestId('overall-status')).toHaveText('Healthy')
  await expect(page.getByTestId('component-database')).toContainText('up')
  await expect(page.getByTestId('component-redis')).toContainText('up')
  await expect(page.getByTestId('component-celery')).toContainText('up')
})
