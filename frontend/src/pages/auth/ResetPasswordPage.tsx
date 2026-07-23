import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'

import { ApiError, api } from '../../api/client'

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams()
  const token = searchParams.get('token')

  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const [done, setDone] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setPending(true)
    try {
      // The backend's ResetPasswordSerializer names this field `new_password`,
      // not `password` — match it exactly, or the request 400s.
      await api.post('/api/v1/auth/reset-password/', { token, new_password: password })
      setDone(true)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not reach the server. Try again.')
    } finally {
      setPending(false)
    }
  }

  if (token === null) {
    return (
      <main>
        <h1>Choose a new password</h1>
        <p role="alert">This link is missing its reset token.</p>
        <p>
          <Link to="/forgot-password">Request a new link</Link>
        </p>
      </main>
    )
  }

  if (done) {
    return (
      <main>
        <h1>Password changed</h1>
        <p role="status">Your password is set. Existing sessions were signed out.</p>
        <p>
          <Link to="/login">Sign in</Link>
        </p>
      </main>
    )
  }

  return (
    <main>
      <h1>Choose a new password</h1>
      <form onSubmit={handleSubmit} noValidate>
        {error !== null && (
          <p role="alert" id="reset-error">
            {error}
          </p>
        )}
        <p>
          <label htmlFor="reset-password">New password</label>
          <input
            id="reset-password"
            name="password"
            type="password"
            autoComplete="new-password"
            required
            value={password}
            aria-describedby={error === null ? undefined : 'reset-error'}
            onChange={(event) => setPassword(event.target.value)}
          />
        </p>
        <button type="submit" disabled={pending}>
          {pending ? 'Saving…' : 'Set password'}
        </button>
      </form>
    </main>
  )
}
