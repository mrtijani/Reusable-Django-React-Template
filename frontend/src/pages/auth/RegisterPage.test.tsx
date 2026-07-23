import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { RegisterPage } from './RegisterPage'
import { AuthProvider } from '../../auth/AuthProvider'
import * as client from '../../api/client'
import { ApiError } from '../../api/client'

function renderRegister() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <RegisterPage />
      </AuthProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('RegisterPage', () => {
  it('labels its inputs, with no organization-name field, since the backend derives that itself', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))

    renderRegister()

    expect(screen.getByLabelText('Email')).toBeInTheDocument()
    expect(screen.getByLabelText('Password')).toBeInTheDocument()
    expect(screen.queryByLabelText(/organization/i)).not.toBeInTheDocument()
  })

  it('posts only email and password, and shows a confirmation screen on success', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))
    const post = vi.spyOn(client.api, 'post').mockResolvedValue({})

    renderRegister()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Email'), 'a@example.com')
    await user.type(screen.getByLabelText('Password'), 'pw-123456')
    await user.click(screen.getByRole('button', { name: 'Create account' }))

    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent('a@example.com')
    })
    expect(post).toHaveBeenCalledWith('/api/v1/auth/register/', {
      email: 'a@example.com',
      password: 'pw-123456',
    })
  })

  it('shows the email_already_registered error from the API in an alert region', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))
    vi.spyOn(client.api, 'post').mockRejectedValue(
      new ApiError(409, 'email_already_registered', 'That email address is already registered.', undefined),
    )

    renderRegister()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Email'), 'a@example.com')
    await user.type(screen.getByLabelText('Password'), 'pw-123456')
    await user.click(screen.getByRole('button', { name: 'Create account' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('That email address is already registered.')
    })
    expect(screen.getByRole('button', { name: 'Create account' })).toBeEnabled()
  })
})
