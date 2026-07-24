import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'

import { ApiError, api } from '../../api/client'
import { Alert, Skeleton } from '../../design'
import { AuthLayout } from './AuthLayout'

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

  // A verification token is single-use. React re-runs this effect under
  // StrictMode, and would again on any remount (fast refresh, route revisit).
  // Posting the same token twice consumes it on the first call and then fails
  // the second with "already used", flipping a genuine success to a displayed
  // failure. This ref guards each token to at most one submission per mount, so
  // there is no `cancelled` flag: dropping the first (still valid) response to
  // let a re-run retry would just re-consume the token. A real page reload is a
  // fresh mount with a fresh ref, so the single-use replay path is unaffected.
  const submittedToken = useRef<string | null>(null)

  useEffect(() => {
    if (token === null) return
    if (submittedToken.current === token) return
    submittedToken.current = token

    api
      .post('/api/v1/auth/verify-email/', { token })
      .then(() => {
        setState('verified')
      })
      .catch((caught: unknown) => {
        setState('failed')
        setError(caught instanceof ApiError ? caught.message : 'Could not reach the server. Try again.')
      })
  }, [token])

  return (
    <AuthLayout title="Verify your email">
      {state === 'verifying' && (
        <div role="status">
          <span className="sr-only">Verifying…</span>
          <Skeleton lines={2} />
        </div>
      )}
      {state === 'verified' && (
        <>
          <Alert tone="success" data-testid="verify-result">
            Your email address is confirmed. You can sign in now.
          </Alert>
          <p>
            <Link to="/login">Sign in</Link>
          </p>
        </>
      )}
      {state === 'failed' && (
        <>
          <Alert tone="danger" data-testid="verify-result">
            {error}
          </Alert>
          <p>Verification links are single-use and expire after 24 hours.</p>
          <p>
            <Link to="/login">Back to sign in</Link>
          </p>
        </>
      )}
    </AuthLayout>
  )
}
