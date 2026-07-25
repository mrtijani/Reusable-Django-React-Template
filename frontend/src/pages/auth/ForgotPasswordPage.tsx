import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'

import { api } from '../../api/client'
import { Alert, Button, Field, Input } from '../../design'
import { AuthLayout } from './AuthLayout'
import styles from './AuthLayout.module.css'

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
      <AuthLayout title="Check your email" footer={<Link to="/login">Back to sign in</Link>}>
        <Alert tone="info">If {email} has an account, a reset link is on its way. It expires in one hour.</Alert>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout title="Reset your password" footer={<Link to="/login">Back to sign in</Link>}>
      <form className={styles.form} onSubmit={handleSubmit} noValidate>
        <Field id="forgot-email" label="Email" required>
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

        <Button type="submit" variant="primary" fullWidth loading={pending}>
          {pending ? 'Sending…' : 'Send reset link'}
        </Button>
      </form>
    </AuthLayout>
  )
}
