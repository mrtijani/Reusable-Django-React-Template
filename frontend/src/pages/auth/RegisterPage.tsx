import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'

import { ApiError } from '../../api/client'
import { useAuth } from '../../auth/AuthProvider'
import { Alert, Button, Field, Input } from '../../design'
import { AuthLayout } from './AuthLayout'
import styles from './AuthLayout.module.css'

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
      <AuthLayout title="Check your email" footer={<Link to="/login">Back to sign in</Link>}>
        <Alert tone="success">
          We sent a verification link to {email}. The account stays inactive until the link is
          opened.
        </Alert>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout title="Create an account" footer={<Link to="/login">Already have an account?</Link>}>
      <form className={styles.form} onSubmit={handleSubmit} noValidate>
        {error !== null && (
          <Alert tone="danger" id="register-error">
            {error}
          </Alert>
        )}

        <Field id="register-first-name" label="First name" required>
          {(props) => (
            <Input
              {...props}
              name="firstName"
              type="text"
              autoComplete="given-name"
              value={firstName}
              onChange={(event) => setFirstName(event.target.value)}
            />
          )}
        </Field>

        <Field id="register-last-name" label="Last name" required>
          {(props) => (
            <Input
              {...props}
              name="lastName"
              type="text"
              autoComplete="family-name"
              value={lastName}
              onChange={(event) => setLastName(event.target.value)}
            />
          )}
        </Field>

        <Field id="register-email" label="Email" required>
          {(props) => (
            <Input
              {...props}
              name="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          )}
        </Field>

        <Field id="register-password" label="Password" required>
          {(props) => (
            <Input
              {...props}
              name="password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          )}
        </Field>

        <Field
          id="register-organization-name"
          label="Organization name"
          required
          hint="You're naming your own organization and will become its Owner — you can rename it later in organization settings."
        >
          {(props) => (
            <Input
              {...props}
              name="organizationName"
              type="text"
              autoComplete="organization"
              value={organizationName}
              onChange={(event) => setOrganizationName(event.target.value)}
            />
          )}
        </Field>

        <Button type="submit" variant="primary" fullWidth loading={pending}>
          {pending ? 'Creating…' : 'Create account'}
        </Button>
      </form>
    </AuthLayout>
  )
}
