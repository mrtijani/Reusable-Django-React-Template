import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'

import { ApiError, api } from '../../api/client'

type State = 'verifying' | 'verified' | 'failed'

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams()
  const token = searchParams.get('token')

  // A missing token is a fact about the URL, not an outcome of a request — it
  // is derived directly from render rather than pushed into state from an
  // effect, so there is no request to cancel and no cascading setState.
  const [state, setState] = useState<State>(token === null ? 'failed' : 'verifying')
  const [error, setError] = useState<string | null>(
    token === null ? 'This link is missing its verification token.' : null,
  )

  useEffect(() => {
    if (token === null) return

    let cancelled = false
    api
      .post('/api/v1/auth/verify-email/', { token })
      .then(() => {
        if (cancelled) return
        setState('verified')
      })
      .catch((caught: unknown) => {
        if (cancelled) return
        setState('failed')
        setError(caught instanceof ApiError ? caught.message : 'Could not reach the server. Try again.')
      })
    return () => {
      cancelled = true
    }
  }, [token])

  return (
    <main>
      <h1>Verify your email</h1>
      {state === 'verifying' && <p role="status">Verifying…</p>}
      {state === 'verified' && (
        <>
          <p role="status" data-testid="verify-result">
            Your email address is confirmed. You can sign in now.
          </p>
          <p>
            <Link to="/login">Sign in</Link>
          </p>
        </>
      )}
      {state === 'failed' && (
        <>
          <p role="alert" data-testid="verify-result">
            {error}
          </p>
          <p>Verification links are single-use and expire after 24 hours.</p>
          <p>
            <Link to="/login">Back to sign in</Link>
          </p>
        </>
      )}
    </main>
  )
}
