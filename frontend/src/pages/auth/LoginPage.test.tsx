import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { LoginPage } from './LoginPage'
import { AuthProvider } from '../../auth/AuthProvider'
import * as client from '../../api/client'
import { ApiError } from '../../api/client'

function renderLogin() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <LoginPage />
      </AuthProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('LoginPage', () => {
  it('labels its inputs so they are reachable by name', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))

    renderLogin()

    expect(screen.getByLabelText('Email')).toBeInTheDocument()
    expect(screen.getByLabelText('Password')).toBeInTheDocument()
  })

  it('disables the submit button while the request is pending', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))
    let release: () => void = () => {}
    vi.spyOn(client.api, 'post').mockReturnValue(
      new Promise<unknown>((resolve) => {
        release = () => resolve({})
      }),
    )

    renderLogin()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Email'), 'a@example.com')
    await user.type(screen.getByLabelText('Password'), 'pw-12345')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Signing in…' })).toBeDisabled()
    })
    release()
  })

  it('shows the API error message in an alert region', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))
    vi.spyOn(client.api, 'post').mockRejectedValue(
      new ApiError(400, 'invalid_credentials', 'Invalid email or password.', undefined),
    )

    renderLogin()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Email'), 'a@example.com')
    await user.type(screen.getByLabelText('Password'), 'wrong')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Invalid email or password.')
    })
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeEnabled()
  })

  it('offers a way to resend verification when the account is unverified', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))
    vi.spyOn(client.api, 'post').mockRejectedValue(
      new ApiError(403, 'email_not_verified', 'Confirm your email address first.', undefined),
    )

    renderLogin()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Email'), 'a@example.com')
    await user.type(screen.getByLabelText('Password'), 'pw-12345')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Resend the verification email' })).toBeInTheDocument()
    })
  })
})
