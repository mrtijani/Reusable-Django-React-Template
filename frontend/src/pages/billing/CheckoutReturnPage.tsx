import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'

import { verify } from '../../api/billing'
import { ApiError } from '../../api/client'
import { Alert, Button, Skeleton } from '../../design'

type Outcome = { kind: 'pending' } | { kind: 'done'; status: string } | { kind: 'error'; message: string }

/**
 * Where Paystack redirects the browser back to after checkout. It reads the
 * `reference` query param the gateway appends and calls VerifyView, which is
 * idempotent (see api/v1/billing/views.py::VerifyView) — replaying this page
 * (a refresh, a back-button) never double-activates or double-invoices.
 */
export function CheckoutReturnPage() {
  const { slug = '' } = useParams<{ slug: string }>()
  const [searchParams] = useSearchParams()
  const reference = searchParams.get('reference') ?? ''
  const navigate = useNavigate()

  const [outcome, setOutcome] = useState<Outcome>({ kind: 'pending' })

  // The user-initiated retry. It does not need the mount effect's
  // cancellation guard: a retry that resolves after unmount only sets state
  // on a dead component if the user navigated away mid-retry.
  const load = useCallback(() => {
    setOutcome({ kind: 'pending' })
    // The missing-reference case is routed through the same promise chain as
    // the verify call, rather than setting state synchronously in the effect
    // body, so every state update here happens from a settled-promise
    // callback.
    const attempt = reference === '' ? Promise.reject(new Error('missing-reference')) : verify(slug, reference)
    attempt.then(
      (result) => {
        setOutcome({ kind: 'done', status: result.status })
      },
      (caught: unknown) => {
        if (reference === '') {
          setOutcome({ kind: 'error', message: 'No payment reference was provided.' })
          return
        }
        setOutcome({
          kind: 'error',
          message: caught instanceof ApiError ? caught.message : 'Could not verify that payment.',
        })
      },
    )
  }, [slug, reference])

  useEffect(() => {
    let cancelled = false
    const attempt = reference === '' ? Promise.reject(new Error('missing-reference')) : verify(slug, reference)
    attempt.then(
      (result) => {
        if (cancelled) return
        setOutcome({ kind: 'done', status: result.status })
      },
      (caught: unknown) => {
        if (cancelled) return
        if (reference === '') {
          setOutcome({ kind: 'error', message: 'No payment reference was provided.' })
          return
        }
        setOutcome({
          kind: 'error',
          message: caught instanceof ApiError ? caught.message : 'Could not verify that payment.',
        })
      },
    )
    return () => {
      cancelled = true
    }
  }, [slug, reference])

  return (
    <>
      <h1>Confirming your payment</h1>

      {outcome.kind === 'pending' && (
        <>
          <Skeleton lines={2} />
          <Alert tone="info">Verifying your payment…</Alert>
        </>
      )}

      {outcome.kind === 'done' && (
        <>
          <Alert tone="success" data-testid="verify-result">
            Payment status: {outcome.status}
          </Alert>
          <Button variant="primary" onClick={() => navigate(`/orgs/${slug}/billing`)}>
            Back to billing
          </Button>
        </>
      )}

      {outcome.kind === 'error' && (
        <>
          <Alert tone="danger" onRetry={load}>
            {outcome.message}
          </Alert>
          <p>
            <Link to={`/orgs/${slug}/billing`}>Back to billing</Link>
          </p>
        </>
      )}
    </>
  )
}
