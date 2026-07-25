import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'

import { ApiError, api } from '../../api/client'
import { Alert, Button, Field, Input } from '../../design'
import { AuthLayout } from './AuthLayout'
import styles from './AuthLayout.module.css'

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
      <AuthLayout title="Choose a new password" footer={<Link to="/forgot-password">Request a new link</Link>}>
        <Alert tone="danger">This link is missing its reset token.</Alert>
      </AuthLayout>
    )
  }

  if (done) {
    return (
      <AuthLayout title="Password changed" footer={<Link to="/login">Sign in</Link>}>
        <Alert tone="success">Your password is set. Existing sessions were signed out.</Alert>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout title="Choose a new password">
      <form className={styles.form} onSubmit={handleSubmit} noValidate>
        {error !== null && (
          <Alert tone="danger" id="reset-error">
            {error}
          </Alert>
        )}

        <Field id="reset-password" label="New password" required>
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

        <Button type="submit" variant="primary" fullWidth loading={pending}>
          {pending ? 'Saving…' : 'Set password'}
        </Button>
      </form>
    </AuthLayout>
  )
}
