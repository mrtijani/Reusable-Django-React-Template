import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'

import { ApiError, api } from '../../api/client'
import { useAuth } from '../../auth/AuthProvider'
import { Alert, Button, Field, Input } from '../../design'
import { AuthLayout } from './AuthLayout'
import styles from './AuthLayout.module.css'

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
    <AuthLayout
      title="Sign in"
      footer={
        <>
          <Link to="/forgot-password">Forgot your password?</Link>
          <Link to="/register">Create an account</Link>
        </>
      }
    >
      <form className={styles.form} onSubmit={handleSubmit} noValidate>
        {error !== null && (
          <Alert tone="danger" id="login-error">
            {error}
          </Alert>
        )}

        <Field id="login-email" label="Email" required>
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

        <Field id="login-password" label="Password" required>
          {(props) => (
            <Input
              {...props}
              name="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          )}
        </Field>

        <Button type="submit" variant="primary" fullWidth loading={pending}>
          {pending ? 'Signing in…' : 'Sign in'}
        </Button>

        {unverified && (
          <>
            <Button variant="secondary" fullWidth onClick={() => void handleResend()}>
              Resend the verification email
            </Button>
            {resent && <Alert tone="info">If that address needs verifying, a new link is on its way.</Alert>}
          </>
        )}
      </form>
    </AuthLayout>
  )
}
