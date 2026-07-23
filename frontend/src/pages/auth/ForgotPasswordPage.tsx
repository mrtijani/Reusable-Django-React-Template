import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'

import { api } from '../../api/client'

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [pending, setPending] = useState(false)
  const [done, setDone] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPending(true)
    try {
      await api.post('/api/v1/auth/forgot-password/', { email })
    } catch {
      // The endpoint returns 204 for known and unknown addresses alike, so the
      // screen must show the same thing either way. Reporting a failure here
      // would rebuild the account-enumeration oracle the backend avoids — and
      // that holds even for a network-level failure, not just a 4xx.
    } finally {
      setPending(false)
      setDone(true)
    }
  }

  if (done) {
    return (
      <main>
        <h1>Check your email</h1>
        <p role="status">If {email} has an account, a reset link is on its way. It expires in one hour.</p>
        <p>
          <Link to="/login">Back to sign in</Link>
        </p>
      </main>
    )
  }

  return (
    <main>
      <h1>Reset your password</h1>
      <form onSubmit={handleSubmit} noValidate>
        <p>
          <label htmlFor="forgot-email">Email</label>
          <input
            id="forgot-email"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </p>
        <button type="submit" disabled={pending}>
          {pending ? 'Sending…' : 'Send reset link'}
        </button>
      </form>
      <p>
        <Link to="/login">Back to sign in</Link>
      </p>
    </main>
  )
}
