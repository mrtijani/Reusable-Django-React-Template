import { execFileSync } from 'node:child_process'

import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

import { expectNoHorizontalOverflow } from './mobile-overflow'

/**
 * Below the AppShell's md breakpoint the primary nav lives in an off-canvas
 * drawer (AppShell.module.css's `.sidebar`), reachable only via the hamburger
 * button — on the `mobile` Playwright project (375px) the nav links this spec
 * clicks are off-screen until the drawer is opened. The button itself is
 * `display: none` at md+ (desktop project), so this is a no-op there.
 */
async function openMobileNavIfPresent(page: Page): Promise<void> {
  const opener = page.getByRole('button', { name: 'Open navigation' })
  if (await opener.isVisible()) await opener.click()
}

/**
 * The full identity flow against the real running stack
 * (browser -> Vite -> Django -> Postgres / Redis / Celery).
 *
 * Email in development uses the console adapter (Task 5), so the verification
 * link is only in the backend's log. Rather than scraping logs, this test asks
 * the backend to issue a fresh token via a DEBUG-only management command.
 * Tokens are stored hashed, so recovering the emailed one is impossible by
 * design — issuing a new one is the correct workaround, not a shortcut. The
 * token is still consumed through the real POST /api/v1/auth/verify-email/
 * endpoint, so verification is genuine, not stubbed.
 */
function issueVerificationToken(email: string): string {
  const output = execFileSync(
    'docker',
    ['compose', 'exec', '-T', 'backend', 'python', 'manage.py', 'issue_verification_token', email],
    { cwd: '..', encoding: 'utf-8' },
  )
  return output.trim()
}

function uniqueEmail(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.floor(Math.random() * 10_000)}@example.test`
}

const PASSWORD = 'e2e-password-12345'

test('register, verify, sign in, invite a member, and sign out', async ({ page }) => {
  // See billing.spec.ts's identical rationale: a single `docker compose exec`
  // (issueVerificationToken) can itself approach the default 30s budget on a
  // loaded host. Every assertion below is unchanged.
  test.setTimeout(60_000)

  const owner = uniqueEmail('owner')
  const invitee = uniqueEmail('invitee')
  const organizationName = `Analytical Engines ${Date.now()}`

  // --- register -------------------------------------------------------------
  // The registrant now names their own organization at signup (first name,
  // last name, and organization name are all required) — the assertion below
  // (under "registration made the registrant an Owner") checks that this exact,
  // distinctive name is what shows up in the authenticated UI, proving the
  // backend used the PROVIDED name rather than deriving one from the address.
  await page.goto('/register')
  await expectNoHorizontalOverflow(page)
  await page.getByLabel('First name').fill('Ada')
  await page.getByLabel('Last name').fill('Lovelace')
  await page.getByLabel('Email').fill(owner)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByLabel('Organization name').fill(organizationName)
  await page.getByRole('button', { name: 'Create account' }).click()

  await expect(page.getByRole('heading', { name: 'Check your email' })).toBeVisible()
  await expectNoHorizontalOverflow(page)

  // Register the invitee too, so an account exists for that address. Inviting an
  // address that already has an account creates a visible INVITED membership in
  // the inviting org's member list; inviting an unknown address creates only an
  // Invitation row, which the member list (memberships only) does not render.
  // Registration does not log the invitee in, so the owner flow below is
  // unaffected.
  await page.goto('/register')
  await page.getByLabel('First name').fill('Grace')
  await page.getByLabel('Last name').fill('Hopper')
  await page.getByLabel('Email').fill(invitee)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByLabel('Organization name').fill(`${organizationName} (invitee)`)
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByRole('heading', { name: 'Check your email' })).toBeVisible()
  await expectNoHorizontalOverflow(page)

  // --- an unverified account cannot sign in ---------------------------------
  await page.goto('/login')
  await expectNoHorizontalOverflow(page)
  await page.getByLabel('Email').fill(owner)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Resend the verification email' })).toBeVisible()
  await expectNoHorizontalOverflow(page)

  // --- verify ---------------------------------------------------------------
  const token = issueVerificationToken(owner)
  await page.goto(`/verify?token=${encodeURIComponent(token)}`)
  await expect(page.getByTestId('verify-result')).toContainText('confirmed')
  await expectNoHorizontalOverflow(page)

  // --- a single-use token cannot be replayed --------------------------------
  await page.goto(`/verify?token=${encodeURIComponent(token)}`)
  await expect(page.getByTestId('verify-result')).not.toContainText('confirmed')
  await expectNoHorizontalOverflow(page)

  // --- sign in and reach the protected page ---------------------------------
  await page.goto('/login')
  await page.getByLabel('Email').fill(owner)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()

  // The signed-in identity comes from GET /api/v1/auth/me/ — it can only carry
  // this address if Django read the account it just activated out of Postgres.
  await expect(page.getByRole('heading', { name: 'System status' })).toBeVisible()
  await expect(page.getByTestId('signed-in-as')).toContainText(owner)
  await expectNoHorizontalOverflow(page)

  // Through-the-stack proof (restores what Phase 1's smoke test covered before
  // `/` was auth-gated in Task 18): the home page renders the live health report
  // the backend assembles from Postgres, Redis, AND Celery. "Healthy" here can
  // only be true if every one of those answered — static markup cannot fake it.
  await expect(page.getByTestId('overall-status')).toHaveText('Healthy')

  // The session cookies must be unreadable by JavaScript, or the whole
  // httpOnly-cookie decision in the spec bought nothing.
  const cookies = await page.context().cookies()
  const access = cookies.find((cookie) => cookie.name === 'access')
  expect(access?.httpOnly).toBe(true)
  expect(await page.evaluate(() => document.cookie)).not.toContain('access=')

  // --- registration made the registrant an Owner, using the PROVIDED name ---
  await openMobileNavIfPresent(page)
  await page.getByRole('link', { name: 'Organizations' }).click()
  await expect(page.getByRole('heading', { name: 'Organizations' })).toBeVisible()
  // The org carries the exact name typed at registration — not one derived
  // from the address — and the registrant holds the Owner role on it. Both
  // come straight from the backend's memberships.
  await expect(page.getByRole('row').filter({ hasText: organizationName })).toBeVisible()
  await expect(page.getByRole('row').filter({ hasText: 'Owner' })).toBeVisible()
  await expectNoHorizontalOverflow(page)

  // --- invite a member ------------------------------------------------------
  await openMobileNavIfPresent(page)
  await page.getByRole('link', { name: 'Members' }).first().click()
  await expect(page.getByRole('heading', { name: /^Members of / })).toBeVisible()
  await expectNoHorizontalOverflow(page)

  // The invite form now lives behind a Modal (Task 16's restyle) rather than
  // being inline on the page — open it first.
  await page.getByRole('button', { name: 'Invite a member' }).click()
  await page.getByLabel('Invite by email').fill(invitee)
  await page.getByRole('button', { name: 'Send invitation' }).click()

  // The invited account appears in the member list with an "invited" status —
  // this list is served by GET /api/v1/orgs/<slug>/members/, so its presence
  // proves the invitation was written and read back through the real backend.
  const invitedRow = page.getByRole('row').filter({ hasText: invitee })
  await expect(invitedRow).toBeVisible()
  await expect(invitedRow).toContainText('Invited')
  await expectNoHorizontalOverflow(page)

  // --- sign out -------------------------------------------------------------
  // Sign out now lives in the AppShell header's user menu (AuthenticatedLayout),
  // not on HomePage itself — open the menu (its trigger is labelled with the
  // signed-in user's email) then choose "Sign out".
  await page.goto('/')
  await page.getByRole('button', { name: owner }).click()
  await page.getByRole('menuitem', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  await expectNoHorizontalOverflow(page)

  // The protected route must not be reachable after logout.
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  await expectNoHorizontalOverflow(page)
})
