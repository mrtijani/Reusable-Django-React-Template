import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

import { expect, test } from '@playwright/test'

import { expectNoHorizontalOverflow } from './mobile-overflow'

/**
 * The billing flow against the real running stack (browser -> Vite -> Django
 * -> Postgres / Redis, and the webhook path Paystack itself would use).
 *
 * There is no external network here (see AGENTS.md / this project's "no live
 * third-party calls in tests" rule), so the payment gateway is the StubGateway
 * (PAYMENT_GATEWAY_ADAPTER=stub) — checkout still creates a real, PENDING
 * Payment row and a real INCOMPLETE Subscription through the real backend.
 * What a live Paystack account would do next — POST a signed
 * `charge.success` webhook — is reproduced here with the
 * `emit_paystack_webhook` management command (DEBUG-only, mirroring
 * `issue_verification_token`'s pattern in identity.spec.ts): it prints a
 * body + HMAC-SHA512 signature that verifies against the exact same
 * `integrations/paystack/signature.py` the webhook view checks. The webhook
 * is then POSTed for real, over HTTP, at the real endpoint — activation is
 * observed through the UI afterwards, not asserted against a database row.
 */

function dockerCompose(args: string[]): string {
  return execFileSync('docker', ['compose', ...args], { cwd: '..', encoding: 'utf-8' }).trim()
}

function issueVerificationToken(email: string): string {
  return dockerCompose(['exec', '-T', 'backend', 'python', 'manage.py', 'issue_verification_token', email])
}

/** Idempotent by slug — safe to call every run, even against a stack a prior run already seeded. */
function seedDemoPlan(): string {
  return dockerCompose(['exec', '-T', 'backend', 'python', 'manage.py', 'seed_demo_plan'])
}

interface SignedWebhook {
  body: string
  signature: string
}

function emitPaystackWebhook(subscriptionId: string, reference: string): SignedWebhook {
  const output = dockerCompose([
    'exec',
    '-T',
    'backend',
    'python',
    'manage.py',
    'emit_paystack_webhook',
    '--subscription',
    subscriptionId,
    '--event',
    'charge.success',
    '--reference',
    reference,
  ])
  return JSON.parse(output) as SignedWebhook
}

/**
 * The API origin the BROWSER talks to (VITE_API_BASE_URL — see api/client.ts),
 * derived from the repo's .env the same way scripts/test.sh derives its env
 * guard's variable list: read from the source of truth rather than
 * hand-hardcoding a port that will drift the moment .env's BACKEND_PORT does.
 */
function readApiBaseUrl(): string {
  try {
    const envFile = readFileSync(join('..', '.env'), 'utf-8')
    const match = envFile.match(/^VITE_API_BASE_URL=(.*)$/m)
    if (match && match[1].trim() !== '') return match[1].trim()
  } catch {
    // fall through to the default below
  }
  return 'http://localhost:8000'
}

const API_BASE_URL = readApiBaseUrl()

function uniqueEmail(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.floor(Math.random() * 10_000)}@example.test`
}

const PASSWORD = 'e2e-password-12345'

test('subscribe, replay a signed Paystack webhook, and see the subscription activate', async ({
  page,
  request,
}) => {
  // This spec shells out to `docker compose exec` three times (seedDemoPlan,
  // issueVerificationToken, emitPaystackWebhook). On a loaded host each exec can
  // take ~10s to attach to the container, which alone can exceed Playwright's
  // default 30s per-test budget before any browser work begins — the other specs
  // shell out only once and stay well under it. The timeout is raised to cover
  // that host latency; every assertion below is unchanged, so this cannot mask a
  // product regression.
  test.setTimeout(120_000)

  const owner = uniqueEmail('billing-owner')
  const organizationName = `Billing Test Org ${Date.now()}`

  seedDemoPlan()

  // --- register, verify, sign in --------------------------------------------
  await page.goto('/register')
  await page.getByLabel('First name').fill('Billie')
  await page.getByLabel('Last name').fill('Ledger')
  await page.getByLabel('Email').fill(owner)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByLabel('Organization name').fill(organizationName)
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByRole('heading', { name: 'Check your email' })).toBeVisible()
  await expectNoHorizontalOverflow(page)

  const token = issueVerificationToken(owner)
  await page.goto(`/verify?token=${encodeURIComponent(token)}`)
  await expect(page.getByTestId('verify-result')).toContainText('confirmed')
  await expectNoHorizontalOverflow(page)

  await page.goto('/login')
  await page.getByLabel('Email').fill(owner)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'System status' })).toBeVisible()
  await expectNoHorizontalOverflow(page)

  // --- find the org this registration created, and its slug -----------------
  await page.goto('/orgs')
  const membershipRow = page.getByRole('row').filter({ hasText: organizationName })
  await expect(membershipRow).toBeVisible()
  await expectNoHorizontalOverflow(page)
  // The organization switcher renders memberships as a Table (Task 16); the
  // stable identifier is now the `membership-<slug>` testid on the name cell's
  // span, not the row itself.
  const testId = await membershipRow.locator('[data-testid^="membership-"]').getAttribute('data-testid')
  expect(testId).not.toBeNull()
  const slug = (testId ?? '').replace(/^membership-/, '')
  expect(slug).not.toBe('')

  // --- checkout: subscribe to the seeded plan --------------------------------
  await page.goto(`/orgs/${slug}/billing`)
  await expect(page.getByTestId('current-plan')).toContainText('No active subscription')
  await expect(page.getByTestId('plan-e2e-demo')).toBeVisible()
  await expectNoHorizontalOverflow(page)

  // The stub gateway returns a real-looking but unreachable authorization_url
  // (https://pay.test/<reference>) that the page then navigates the browser
  // to (see billing.ts's `redirectTo`). That cross-origin navigation tears
  // down the frame's CDP target the instant it starts, which races (and
  // sometimes beats) Playwright reading the PRECEDING checkout response's
  // body — hence routing the checkout POST through our own handler below,
  // which reads the body itself (via `route.fetch()`, decoupled from the
  // frame's lifecycle) before handing the real response back to the page.
  // The pay.test navigation itself is routed to a harmless response — the
  // test does not need it to succeed, only the checkout POST that precedes it.
  let checkoutBody: { authorization_url: string; reference: string } | undefined
  await page.route('**/billing/checkout/', async (route) => {
    const response = await route.fetch()
    checkoutBody = (await response.json()) as { authorization_url: string; reference: string }
    await route.fulfill({ response })
  })
  await page.route('https://pay.test/**', async (route) => {
    await route.fulfill({ status: 200, contentType: 'text/plain', body: 'stub gateway page' })
  })

  await page.getByRole('button', { name: 'Subscribe to E2E Demo' }).click()
  await expect.poll(() => checkoutBody !== undefined, { timeout: 10_000 }).toBe(true)
  checkoutBody = checkoutBody as { authorization_url: string; reference: string }

  // CheckoutView names the reference `chk_<subscription id>_<random>` (see
  // api/v1/billing/views.py::CheckoutView) — recovering the id from it avoids
  // a second round trip just to look the subscription up.
  const referenceMatch = /^chk_(\d+)_/.exec(checkoutBody.reference)
  expect(referenceMatch).not.toBeNull()
  const subscriptionId = (referenceMatch as RegExpExecArray)[1]

  // --- replay what Paystack would send: a signed charge.success webhook -----
  const webhook = emitPaystackWebhook(subscriptionId, checkoutBody.reference)
  const webhookResponse = await request.post(`${API_BASE_URL}/api/v1/billing/webhook/paystack/`, {
    data: webhook.body,
    headers: {
      'Content-Type': 'application/json',
      'X-Paystack-Signature': webhook.signature,
    },
  })
  expect(webhookResponse.status()).toBe(200)

  // --- the subscription is now active, through the real backend -------------
  await page.goto(`/orgs/${slug}/billing`)
  await expect(page.getByTestId('current-plan')).toContainText('E2E Demo')
  await expect(page.getByTestId('current-plan')).toContainText('active')
  await expectNoHorizontalOverflow(page)
})
