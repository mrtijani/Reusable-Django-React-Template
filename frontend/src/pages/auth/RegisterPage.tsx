import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'

import { ApiError } from '../../api/client'
import { useAuth } from '../../auth/AuthProvider'

export function RegisterPage() {
  const { register } = useAuth()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [organizationName, setOrganizationName] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const [done, setDone] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setPending(true)
    try {
      await register({ email, password, firstName, lastName, organizationName })
      setDone(true)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not reach the server. Try again.')
    } finally {
      setPending(false)
    }
  }

  if (done) {
    return (
      <main>
        <h1>Check your email</h1>
        <p role="status">
          We sent a verification link to {email}. The account stays inactive until the link is opened.
        </p>
        <p>
          <Link to="/login">Back to sign in</Link>
        </p>
      </main>
    )
  }

  return (
    <main>
      <h1>Create an account</h1>
      <form onSubmit={handleSubmit} noValidate>
        {error !== null && (
          <p role="alert" id="register-error">
            {error}
          </p>
        )}

        <p>
          <label htmlFor="register-first-name">First name</label>
          <input
            id="register-first-name"
            name="firstName"
            type="text"
            autoComplete="given-name"
            required
            value={firstName}
            aria-describedby={error === null ? undefined : 'register-error'}
            onChange={(event) => setFirstName(event.target.value)}
          />
        </p>

        <p>
          <label htmlFor="register-last-name">Last name</label>
          <input
            id="register-last-name"
            name="lastName"
            type="text"
            autoComplete="family-name"
            required
            value={lastName}
            aria-describedby={error === null ? undefined : 'register-error'}
            onChange={(event) => setLastName(event.target.value)}
          />
        </p>

        <p>
          <label htmlFor="register-email">Email</label>
          <input
            id="register-email"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            aria-describedby={error === null ? undefined : 'register-error'}
            onChange={(event) => setEmail(event.target.value)}
          />
        </p>

        <p>
          <label htmlFor="register-password">Password</label>
          <input
            id="register-password"
            name="password"
            type="password"
            autoComplete="new-password"
            required
            value={password}
            aria-describedby={error === null ? undefined : 'register-error'}
            onChange={(event) => setPassword(event.target.value)}
          />
        </p>

        <p>
          <label htmlFor="register-organization-name">Organization name</label>
          <input
            id="register-organization-name"
            name="organizationName"
            type="text"
            autoComplete="organization"
            required
            value={organizationName}
            aria-describedby={error === null ? undefined : 'register-error'}
            onChange={(event) => setOrganizationName(event.target.value)}
          />
        </p>

        <p id="register-org-note">
          You&apos;re naming your own organization and will become its Owner — you can rename it later in
          organization settings.
        </p>

        <button type="submit" disabled={pending}>
          {pending ? 'Creating…' : 'Create account'}
        </button>
      </form>

      <p>
        <Link to="/login">Already have an account?</Link>
      </p>
    </main>
  )
}
