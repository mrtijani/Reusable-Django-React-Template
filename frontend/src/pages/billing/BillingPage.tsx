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
import {
  Alert,
  Badge,
  Button,
  Card,
  EmptyState,
  Modal,
  Radio,
  Skeleton,
  Table,
  Tabs,
  useToast,
} from '../../design'
import type { BadgeTone, Column, TabDefinition } from '../../design'
import styles from './BillingPage.module.css'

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

function subscriptionTone(status: string): BadgeTone {
  switch (status) {
    case 'active':
      return 'success'
    case 'trialing':
      return 'accent'
    case 'past_due':
      return 'warning'
    case 'expired':
    case 'canceled':
      return 'danger'
    default:
      return 'neutral'
  }
}

function paymentTone(status: string): BadgeTone {
  switch (status) {
    case 'success':
      return 'success'
    case 'failed':
      return 'danger'
    case 'pending':
      return 'warning'
    default:
      return 'neutral'
  }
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

type Status = 'loading' | 'loaded' | 'error'
type CancelMode = 'period_end' | 'immediate'

export function BillingPage() {
  const { slug = '' } = useParams<{ slug: string }>()
  const { show } = useToast()

  // Hides buttons the caller cannot use. The backend re-derives
  // billing.manage on every write via HasOrgPermission — this is UX, not the
  // security control (see usePermission's docstring).
  const mayManage = usePermission('billing.manage')

  const [plans, setPlans] = useState<Plan[]>([])
  const [snapshot, setSnapshot] = useState<SubscriptionSnapshot | null>(null)
  const [payments, setPayments] = useState<Payment[]>([])
  const [invoices, setInvoices] = useState<Invoice[]>([])
  const [status, setStatus] = useState<Status>('loading')
  const [loadError, setLoadError] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [pendingSlug, setPendingSlug] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState('overview')
  const [showCancelModal, setShowCancelModal] = useState(false)
  const [cancelMode, setCancelMode] = useState<CancelMode>('period_end')
  const [cancelPending, setCancelPending] = useState(false)

  async function refresh() {
    try {
      const data = await fetchBillingData(slug)
      setPlans(data.plans)
      setSnapshot(data.snapshot)
      setPayments(data.payments)
      setInvoices(data.invoices)
      setStatus('loaded')
      setLoadError(null)
    } catch (caught) {
      setLoadError(caught instanceof ApiError ? caught.message : 'Could not load billing information.')
      setStatus('error')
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
        setStatus('loaded')
      },
      (caught: unknown) => {
        if (cancelled) return
        setLoadError(caught instanceof ApiError ? caught.message : 'Could not load billing information.')
        setStatus('error')
      },
    )
    return () => {
      cancelled = true
    }
  }, [slug])

  const currentPlanSlug = snapshot?.subscription?.plan.slug ?? null
  const subscription = snapshot?.subscription ?? null

  async function handleSubscribe(planSlug: string) {
    setActionError(null)
    setPendingSlug(planSlug)
    try {
      // A brand-new subscription (or resubscribing after cancellation) goes
      // through checkout, which starts a Paystack transaction and returns the
      // page the card is collected on.
      const result = await checkout(slug, planSlug)
      redirectTo(result.authorization_url)
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not start checkout.')
      setPendingSlug(null)
    }
  }

  async function handleChangePlan(plan: Plan) {
    setActionError(null)
    setPendingSlug(plan.slug)
    try {
      // An existing subscription switches plans directly — the backend
      // decides whether that's a prorated upgrade charge or a scheduled
      // downgrade (see ChangePlanView).
      await changePlan(slug, plan.slug)
      await refresh()
      show({ message: `Switched to ${plan.name}.`, tone: 'success' })
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not change plan.')
    } finally {
      setPendingSlug(null)
    }
  }

  async function handleCancel() {
    setActionError(null)
    setCancelPending(true)
    try {
      await cancel(slug, cancelMode === 'period_end')
      await refresh()
      setShowCancelModal(false)
      show({
        message:
          cancelMode === 'period_end'
            ? 'Your subscription will cancel at the end of the billing period.'
            : 'Your subscription has been canceled.',
        tone: 'success',
      })
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not cancel the subscription.')
    } finally {
      setCancelPending(false)
    }
  }

  const paymentColumns: Column<Payment>[] = [
    {
      key: 'purpose',
      header: 'Payment',
      cell: (payment) => <span data-testid={`payment-${payment.id}`}>{payment.purpose}</span>,
    },
    {
      key: 'status',
      header: 'Status',
      cell: (payment) => <Badge tone={paymentTone(payment.status)}>{payment.status}</Badge>,
    },
    {
      key: 'amount',
      header: 'Amount',
      align: 'end',
      cell: (payment) => formatAmount(payment.amount, payment.currency),
    },
  ]

  const invoiceColumns: Column<Invoice>[] = [
    {
      key: 'number',
      header: 'Invoice',
      cell: (invoice) => <span data-testid={`invoice-${invoice.id}`}>{invoice.number}</span>,
    },
    {
      key: 'amount',
      header: 'Amount',
      align: 'end',
      cell: (invoice) => formatAmount(invoice.amount, invoice.currency),
    },
  ]

  const overviewPanel = (
    <div className={styles.section}>
      <Card title="Current plan">
        {subscription === null ? (
          <p data-testid="current-plan">No active subscription.</p>
        ) : (
          <p data-testid="current-plan">
            {subscription.plan.name} — <Badge tone={subscriptionTone(subscription.status)}>{subscription.status}</Badge>
            {subscription.current_period_end !== null && (
              <> · renews {new Date(subscription.current_period_end).toLocaleDateString()}</>
            )}
            {subscription.cancel_at_period_end && ' · cancels at period end'}
          </p>
        )}

        {actionError !== null && <Alert tone="danger">{actionError}</Alert>}

        {mayManage && subscription !== null && !subscription.cancel_at_period_end && (
          <Button variant="danger" onClick={() => setShowCancelModal(true)}>
            Cancel subscription
          </Button>
        )}
      </Card>

      <div>
        <h2>Plans</h2>
        <div className={styles.grid}>
          {plans.map((plan) => {
            const isCurrent = plan.slug === currentPlanSlug
            const isPending = pendingSlug === plan.slug
            return (
              <div key={plan.slug} data-testid={`plan-${plan.slug}`}>
                <Card title={plan.name}>
                  <p>
                    {formatAmount(plan.amount, plan.currency)} / {plan.interval}
                  </p>
                  {mayManage && isCurrent && (
                    <Button variant="primary" disabled>
                      Current plan
                    </Button>
                  )}
                  {mayManage && !isCurrent && subscription === null && (
                    <Button variant="primary" loading={isPending} onClick={() => void handleSubscribe(plan.slug)}>
                      {isPending ? 'Starting checkout…' : `Subscribe to ${plan.name}`}
                    </Button>
                  )}
                  {mayManage && !isCurrent && subscription !== null && (
                    <Button variant="primary" loading={isPending} onClick={() => void handleChangePlan(plan)}>
                      {isPending ? 'Switching…' : `Switch to ${plan.name}`}
                    </Button>
                  )}
                </Card>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )

  const paymentsPanel = (
    <Table
      caption="Payment history"
      rows={payments}
      rowKey={(payment) => String(payment.id)}
      columns={paymentColumns}
      empty={<EmptyState title="No payments yet" description="Payments will appear here once you're billed." />}
    />
  )

  const invoicesPanel = (
    <Table
      caption="Invoices"
      rows={invoices}
      rowKey={(invoice) => String(invoice.id)}
      columns={invoiceColumns}
      empty={<EmptyState title="No invoices yet" description="Invoices will appear here once one is issued." />}
    />
  )

  const tabs: TabDefinition[] = [
    { key: 'overview', label: 'Overview', content: overviewPanel },
    { key: 'payments', label: 'Payments', content: paymentsPanel },
    { key: 'invoices', label: 'Invoices', content: invoicesPanel },
  ]

  return (
    <>
      <h1>Billing for {slug}</h1>
      <p>
        <Link to="/orgs">All organizations</Link>
      </p>

      {status === 'error' && (
        <Alert tone="danger" onRetry={() => void refresh()}>
          {loadError}
        </Alert>
      )}

      {status === 'loading' && <Skeleton lines={8} />}

      {status === 'loaded' && <Tabs label="Billing sections" activeKey={activeTab} onChange={setActiveTab} tabs={tabs} />}

      <Modal
        open={showCancelModal}
        onClose={() => setShowCancelModal(false)}
        title="Cancel your subscription?"
        footer={
          <>
            <Button variant="secondary" onClick={() => setShowCancelModal(false)}>
              Keep subscription
            </Button>
            <Button variant="danger" loading={cancelPending} onClick={() => void handleCancel()}>
              Cancel subscription
            </Button>
          </>
        }
      >
        <p>Choose when the cancellation takes effect. This cannot be undone.</p>
        <Radio
          id="cancel-period-end"
          name="cancel-mode"
          label="At the end of the current billing period"
          checked={cancelMode === 'period_end'}
          onChange={() => setCancelMode('period_end')}
        />
        <Radio
          id="cancel-immediate"
          name="cancel-mode"
          label="Immediately"
          checked={cancelMode === 'immediate'}
          onChange={() => setCancelMode('immediate')}
        />
      </Modal>
    </>
  )
}
