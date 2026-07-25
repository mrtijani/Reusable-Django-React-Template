import { execFileSync } from 'node:child_process'

import { expect, test } from '@playwright/test'

import { expectNoHorizontalOverflow } from './mobile-overflow'

/**
 * The notification slice against the real stack.
 *
 * Uses the DEBUG-only emit_demo_notification command as the trigger rather than
 * contriving a declined card: this test is about the notification pipeline, and
 * routing it through billing would make a billing failure look like a
 * notification failure. Mirrors how the identity spec uses
 * issue_verification_token.
 *
 * The bell now lives in the AuthenticatedLayout header (Task 18's AppShell),
 * so it is present on every protected route; the tests still navigate to
 * /orgs since that page is already needed to prove the org context, and the
 * bell being reachable there proves it as well as anywhere. The bell's
 * unread COUNT polls on an interval, but its notification LIST is
 * fetched only on a closed -> open transition (see NotificationBell.tsx), so
 * the flow below opens the panel after emitting rather than relying on a poll
 * to have populated it.
 */

function dockerCompose(args: string[]): string {
  return execFileSync('docker', ['compose', ...args], { cwd: '..', encoding: 'utf-8' }).trim()
}

function issueVerificationToken(email: string): string {
  return dockerCompose(['exec', '-T', 'backend', 'python', 'manage.py', 'issue_verification_token', email])
}

function emitDemoNotification(email: string, title: string): void {
  dockerCompose([
    'exec', '-T', 'backend',
    'python', 'manage.py', 'emit_demo_notification', email, '--title', title,
  ])
}

function uniqueEmail(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.floor(Math.random() * 10_000)}@example.test`
}

const PASSWORD = 'e2e-password-12345'

async function registerVerifyAndSignIn(
  page: import('@playwright/test').Page,
  options: { firstName: string; lastName: string; email: string; organizationName: string },
): Promise<void> {
  const { firstName, lastName, email, organizationName } = options

  await page.goto('/register')
  await page.getByLabel('First name').fill(firstName)
  await page.getByLabel('Last name').fill(lastName)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByLabel('Organization name').fill(organizationName)
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByRole('heading', { name: 'Check your email' })).toBeVisible()

  const token = issueVerificationToken(email)
  await page.goto(`/verify?token=${encodeURIComponent(token)}`)
  await expect(page.getByTestId('verify-result')).toContainText('confirmed')

  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'System status' })).toBeVisible()
  await expectNoHorizontalOverflow(page)
}

test('a notification reaches the bell and can be marked read', async ({ page }) => {
  // This spec shells out to `docker compose exec` twice (issueVerificationToken
  // inside registerVerifyAndSignIn, then emitDemoNotification) — see
  // billing.spec.ts's identical rationale for why that alone can approach the
  // default 30s budget on a loaded host. Every assertion below is unchanged.
  test.setTimeout(90_000)

  const email = uniqueEmail('notify')
  const title = `Maintenance ${Date.now()}`

  await registerVerifyAndSignIn(page, {
    firstName: 'Nora',
    lastName: 'Ito',
    email,
    organizationName: `Notify Test Org ${Date.now()}`,
  })

  // The bell is mounted only on /orgs — see App.tsx.
  await page.goto('/orgs')
  const bell = page.getByRole('button', { name: 'Notifications' })
  await expect(bell).toBeVisible()
  await expectNoHorizontalOverflow(page)

  // --- the notification appears --------------------------------------------
  emitDemoNotification(email, title)

  // The unread count polls on an interval (not on this reload per se), but a
  // fresh page load also runs the initial pollCount() immediately on mount,
  // so reloading is a reliable way to pick up the just-emitted notification
  // without waiting out the full poll interval.
  await page.reload()
  await expect(page.getByTestId('unread-badge')).toHaveText('1')

  // The list is only fetched on a closed -> open transition, so open the
  // panel now to see the emitted notification's title rendered.
  await bell.click()
  await expect(page.getByText(title)).toBeVisible()
  await expectNoHorizontalOverflow(page)

  // --- and can be marked read ----------------------------------------------
  await page.getByRole('button', { name: 'Mark read' }).first().click()
  await expect(page.getByTestId('unread-badge')).toHaveCount(0)
  await expectNoHorizontalOverflow(page)
})

test('notification preferences persist across a reload', async ({ page }) => {
  // Same docker-exec-latency rationale as the test above (one exec here,
  // via registerVerifyAndSignIn's issueVerificationToken).
  test.setTimeout(60_000)

  const email = uniqueEmail('prefs')

  await registerVerifyAndSignIn(page, {
    firstName: 'Priya',
    lastName: 'Santos',
    email,
    organizationName: `Prefs Test Org ${Date.now()}`,
  })

  await page.goto('/notifications/preferences')
  await expectNoHorizontalOverflow(page)
  // Selected by aria-label of the form "<Category label> — <channel label>"
  // (an EM DASH, not a hyphen) — see PreferencesPage.tsx.
  const billingEmail = page.getByLabel('Billing and subscription — email')
  await expect(billingEmail).toBeChecked()

  // Use a plain click rather than `.uncheck()`: the checkbox is controlled by
  // React state that only flips after `putPreferences()`'s response comes
  // back (see PreferencesPage.tsx's `toggle`), so `.uncheck()`'s built-in
  // "did it flip yet" check can fire before that round trip completes. The
  // `expect(...).not.toBeChecked()` below retries until the state genuinely
  // settles instead of asserting against the click's immediate DOM state.
  await billingEmail.click()
  await expect(billingEmail).not.toBeChecked()
  await expectNoHorizontalOverflow(page)

  await page.reload()
  await expect(page.getByLabel('Billing and subscription — email')).not.toBeChecked()
  await expectNoHorizontalOverflow(page)
})
