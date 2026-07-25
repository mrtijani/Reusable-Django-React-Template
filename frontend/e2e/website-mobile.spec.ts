import { expect, test } from '@playwright/test'

import { expectNoHorizontalOverflow } from './mobile-overflow'

/**
 * The marketing site (website/) has no e2e coverage otherwise, and it is now the
 * larger surface after the Phase 5 restyle. This spec visits every route at
 * whatever viewport the active Playwright project uses — including the 375x667
 * `mobile` project added in playwright.config.ts — and proves each page renders
 * and never scrolls sideways.
 */

const siteUrl = process.env.PUBLIC_SITE_URL ?? 'http://localhost:4321'

const paths = [
  '/',
  '/features',
  '/pricing',
  '/blog',
  '/resources',
  '/faq',
  '/about',
  '/contact',
  '/privacy',
  '/terms',
  '/does-not-exist',
]

for (const path of paths) {
  test(`${path} renders and never scrolls sideways`, async ({ page }) => {
    const response = await page.goto(`${siteUrl}${path}`)
    // Verified against the running `astro dev` server (see compose.yaml's website
    // service): unlike some dev servers, `astro dev` serves 404.astro with a real
    // 404 status even without a production build/preview, so asserting on the
    // status directly (rather than falling back to the page heading) is safe here.
    expect(response?.status()).toBe(path === '/does-not-exist' ? 404 : 200)

    await expect(page.locator('main')).toBeVisible()
    await expectNoHorizontalOverflow(page)
  })
}

test('a blog post renders its content', async ({ page }) => {
  await page.goto(`${siteUrl}/blog`)
  // Both seeded posts are titled "PLACEHOLDER: ..." (see
  // website/src/content/blog/*.md) — matching that word, rather than a specific
  // title, keeps this test from being tied to either post's exact wording.
  await page.getByRole('link', { name: /PLACEHOLDER/ }).first().click()
  // Container.astro's `width="prose"` prop (a layout max-width utility) and the
  // article body's typography wrapper both happen to be named `.prose` — the
  // former wraps the latter (see blog/[slug].astro), so `.prose` matches two
  // elements. `.last()` picks the innermost one, the actual content wrapper.
  await expect(page.locator('.prose').last()).toBeVisible()
  await expectNoHorizontalOverflow(page)
})

test('the legal pages carry the replace-before-launch notice', async ({ page }) => {
  for (const path of ['/privacy', '/terms']) {
    await page.goto(`${siteUrl}${path}`)
    await expect(page.getByRole('note')).toContainText('Placeholder text')
    await expectNoHorizontalOverflow(page)
  }
})
