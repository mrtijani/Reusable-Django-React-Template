import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'

import { verify } from '../../api/billing'
import { ApiError } from '../../api/client'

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

  const [outcome, setOutcome] = useState<Outcome>({ kind: 'pending' })

  useEffect(() => {
    let cancelled = false
    // The missing-reference case is routed through the same promise chain as
    // the verify call, rather than setting state synchronously in the effect
    // body, so every state update here happens from a settled-promise
    // callback.
    const attempt =
      reference === ''
        ? Promise.reject(new Error('missing-reference'))
        : verify(slug, reference)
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
    <main>
      <h1>Confirming your payment</h1>

      {outcome.kind === 'pending' && <p role="status">Verifying your payment…</p>}
      {outcome.kind === 'done' && <p data-testid="verify-result">Payment status: {outcome.status}</p>}
      {outcome.kind === 'error' && <p role="alert">{outcome.message}</p>}

      <p>
        <Link to={`/orgs/${slug}/billing`}>Back to billing</Link>
      </p>
    </main>
  )
}
