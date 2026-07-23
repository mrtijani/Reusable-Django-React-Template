import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'

import {
  cancel,
  changePlan,
  checkout,
  getSubscription,
  listInvoices,
  listPayments,
  listPlans,
} from '../../api/billing'
import type { Invoice, Payment, Plan, SubscriptionSnapshot } from '../../api/billing'
import { ApiError } from '../../api/client'
import { usePermission } from '../../auth/usePermission'

interface BillingData {
  plans: Plan[]
  snapshot: SubscriptionSnapshot
  payments: Payment[]
  invoices: Invoice[]
}

/**
 * Fetches only — no setState — so it can be shared between the mount effect
 * (which must guard against setting state after an unmount/re-run) and the
 * post-action refreshes (which run from event handlers, not an effect).
 */
async function fetchBillingData(slug: string): Promise<BillingData> {
  const [planPage, snapshot, paymentPage, invoicePage] = await Promise.all([
    listPlans(),
    getSubscription(slug),
    listPayments(slug),
    listInvoices(slug),
  ])
  return {
    plans: planPage.results,
    snapshot,
    payments: paymentPage.results,
    invoices: invoicePage.results,
  }
}

function formatAmount(amount: number, currency: string): string {
  return `${(amount / 100).toFixed(2)} ${currency}`
}

/**
 * Module-scope, not a component/hook: eslint-plugin-react-hooks's
 * immutability rule forbids mutating an externally-defined variable (here,
 * the global `window.location`) from within component/hook code, which a
 * plain browser redirect from an event handler necessarily does. Isolating
 * the mutation in a top-level function keeps that escape hatch out of the
 * component body.
 */
function redirectTo(url: string): void {
  window.location.href = url
}

export function BillingPage() {
  const { slug = '' } = useParams<{ slug: string }>()

  // Hides buttons the caller cannot use. The backend re-derives
  // billing.manage on every write via HasOrgPermission — this is UX, not the
  // security control (see usePermission's docstring).
  const mayManage = usePermission('billing.manage')

  const [plans, setPlans] = useState<Plan[]>([])
  const [snapshot, setSnapshot] = useState<SubscriptionSnapshot | null>(null)
  const [payments, setPayments] = useState<Payment[]>([])
  const [invoices, setInvoices] = useState<Invoice[]>([])
  const [error, setError] = useState<string | null>(null)
  const [pendingSlug, setPendingSlug] = useState<string | null>(null)

  async function refresh() {
    try {
      const data = await fetchBillingData(slug)
      setPlans(data.plans)
      setSnapshot(data.snapshot)
      setPayments(data.payments)
      setInvoices(data.invoices)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not load billing information.')
    }
  }

  useEffect(() => {
    let cancelled = false
    fetchBillingData(slug).then(
      (data) => {
        if (cancelled) return
        setPlans(data.plans)
        setSnapshot(data.snapshot)
        setPayments(data.payments)
        setInvoices(data.invoices)
      },
      (caught: unknown) => {
        if (cancelled) return
        setError(caught instanceof ApiError ? caught.message : 'Could not load billing information.')
      },
    )
    return () => {
      cancelled = true
    }
  }, [slug])

  const currentPlanSlug = snapshot?.subscription?.plan.slug ?? null

  async function handleSubscribe(planSlug: string) {
    setError(null)
    setPendingSlug(planSlug)
    try {
      // A brand-new subscription (or resubscribing after cancellation) goes
      // through checkout, which starts a Paystack transaction and returns the
      // page the card is collected on.
      const result = await checkout(slug, planSlug)
      redirectTo(result.authorization_url)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not start checkout.')
      setPendingSlug(null)
    }
  }

  async function handleChangePlan(planSlug: string) {
    setError(null)
    setPendingSlug(planSlug)
    try {
      // An existing subscription switches plans directly — the backend
      // decides whether that's a prorated upgrade charge or a scheduled
      // downgrade (see ChangePlanView).
      await changePlan(slug, planSlug)
      await refresh()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not change plan.')
    } finally {
      setPendingSlug(null)
    }
  }

  async function handleCancel() {
    setError(null)
    try {
      await cancel(slug, true)
      await refresh()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not cancel the subscription.')
    }
  }

  const subscription = snapshot?.subscription ?? null

  return (
    <main>
      <h1>Billing for {slug}</h1>
      <p>
        <Link to="/orgs">All organizations</Link>
      </p>

      {error !== null && <p role="alert">{error}</p>}
      {snapshot === null && error === null && <p role="status">Loading billing information…</p>}

      <section>
        <h2>Current plan</h2>
        {subscription === null ? (
          <p data-testid="current-plan">No active subscription.</p>
        ) : (
          <p data-testid="current-plan">
            {subscription.plan.name} — {subscription.status}
            {subscription.current_period_end !== null && (
              <> · renews {new Date(subscription.current_period_end).toLocaleDateString()}</>
            )}
            {subscription.cancel_at_period_end && ' · cancels at period end'}
          </p>
        )}
        {mayManage && subscription !== null && !subscription.cancel_at_period_end && (
          <button type="button" onClick={() => void handleCancel()}>
            Cancel subscription
          </button>
        )}
      </section>

      <section>
        <h2>Plans</h2>
        <ul>
          {plans.map((plan) => {
            const isCurrent = plan.slug === currentPlanSlug
            return (
              <li key={plan.slug} data-testid={`plan-${plan.slug}`}>
                {plan.name} — {formatAmount(plan.amount, plan.currency)} / {plan.interval}
                {isCurrent && ' (current plan)'}
                {mayManage && !isCurrent && subscription === null && (
                  <button
                    type="button"
                    disabled={pendingSlug === plan.slug}
                    onClick={() => void handleSubscribe(plan.slug)}
                  >
                    {pendingSlug === plan.slug ? 'Starting checkout…' : `Subscribe to ${plan.name}`}
                  </button>
                )}
                {mayManage && !isCurrent && subscription !== null && (
                  <button
                    type="button"
                    disabled={pendingSlug === plan.slug}
                    onClick={() => void handleChangePlan(plan.slug)}
                  >
                    {pendingSlug === plan.slug ? 'Switching…' : `Switch to ${plan.name}`}
                  </button>
                )}
              </li>
            )
          })}
        </ul>
      </section>

      <section>
        <h2>Payment history</h2>
        {payments.length === 0 ? (
          <p>No payments yet.</p>
        ) : (
          <ul>
            {payments.map((payment) => (
              <li key={payment.id} data-testid={`payment-${payment.id}`}>
                {formatAmount(payment.amount, payment.currency)} — {payment.status} ({payment.purpose})
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <h2>Invoices</h2>
        {invoices.length === 0 ? (
          <p>No invoices yet.</p>
        ) : (
          <ul>
            {invoices.map((invoice) => (
              <li key={invoice.id} data-testid={`invoice-${invoice.id}`}>
                {invoice.number} — {formatAmount(invoice.amount, invoice.currency)}
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  )
}
