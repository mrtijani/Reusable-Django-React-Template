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

async function fillAndSubmit(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText('First name'), 'Ada')
  await user.type(screen.getByLabelText('Last name'), 'Lovelace')
  await user.type(screen.getByLabelText('Email'), 'a@example.com')
  await user.type(screen.getByLabelText('Password'), 'pw-123456')
  await user.type(screen.getByLabelText('Organization name'), 'Analytical Engines')
  await user.click(screen.getByRole('button', { name: 'Create account' }))
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('RegisterPage', () => {
  it('labels its first name, last name, email, password, and organization name inputs', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))

    renderRegister()

    expect(screen.getByLabelText('First name')).toBeInTheDocument()
    expect(screen.getByLabelText('Last name')).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toBeInTheDocument()
    expect(screen.getByLabelText('Password')).toBeInTheDocument()
    expect(screen.getByLabelText('Organization name')).toBeInTheDocument()
  })

  it('posts all five fields in snake_case, and shows a confirmation screen on success', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))
    const post = vi.spyOn(client.api, 'post').mockResolvedValue({})

    renderRegister()
    const user = userEvent.setup()
    await fillAndSubmit(user)

    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent('a@example.com')
    })
    expect(post).toHaveBeenCalledWith('/api/v1/auth/register/', {
      email: 'a@example.com',
      password: 'pw-123456',
      first_name: 'Ada',
      last_name: 'Lovelace',
      organization_name: 'Analytical Engines',
    })
  })

  it('shows the email_already_registered error from the API in an alert region', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))
    vi.spyOn(client.api, 'post').mockRejectedValue(
      new ApiError(409, 'email_already_registered', 'That email address is already registered.', undefined),
    )

    renderRegister()
    const user = userEvent.setup()
    await fillAndSubmit(user)

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('That email address is already registered.')
    })
    expect(screen.getByRole('button', { name: 'Create account' })).toBeEnabled()
  })
})
