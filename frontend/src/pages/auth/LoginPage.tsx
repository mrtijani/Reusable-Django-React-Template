import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'

import { ApiError, api } from '../../api/client'
import { useAuth } from '../../auth/AuthProvider'

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [unverified, setUnverified] = useState(false)
  const [pending, setPending] = useState(false)
  const [resent, setResent] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setUnverified(false)
    setPending(true)
    try {
      await login(email, password)
      void navigate('/')
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError(caught.message)
        setUnverified(caught.code === 'email_not_verified')
      } else {
        setError('Could not reach the server. Try again.')
      }
    } finally {
      setPending(false)
    }
  }

  async function handleResend() {
    setResent(false)
    // Always reports success: the endpoint is deliberately silent about whether
    // the address exists, so the UI must be too.
    await api.post('/api/v1/auth/resend-verification/', { email })
    setResent(true)
  }

  return (
    <main>
      <h1>Sign in</h1>
      <form onSubmit={handleSubmit} noValidate>
        {error !== null && (
          <p role="alert" id="login-error">
            {error}
          </p>
        )}

        <p>
          <label htmlFor="login-email">Email</label>
          <input
            id="login-email"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            aria-describedby={error === null ? undefined : 'login-error'}
            onChange={(event) => setEmail(event.target.value)}
          />
        </p>

        <p>
          <label htmlFor="login-password">Password</label>
          <input
            id="login-password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            aria-describedby={error === null ? undefined : 'login-error'}
            onChange={(event) => setPassword(event.target.value)}
          />
        </p>

        <button type="submit" disabled={pending}>
          {pending ? 'Signing in…' : 'Sign in'}
        </button>
      </form>

      {unverified && (
        <p>
          <button type="button" onClick={() => void handleResend()}>
            Resend the verification email
          </button>
          {resent && <span role="status"> If that address needs verifying, a new link is on its way.</span>}
        </p>
      )}

      <p>
        <Link to="/forgot-password">Forgot your password?</Link>
      </p>
      <p>
        <Link to="/register">Create an account</Link>
      </p>
    </main>
  )
}
