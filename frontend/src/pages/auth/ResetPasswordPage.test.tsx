import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { ResetPasswordPage } from './ResetPasswordPage'
import * as client from '../../api/client'
import { ApiError } from '../../api/client'

function renderReset(search: string) {
  return render(
    <MemoryRouter initialEntries={[`/reset-password${search}`]}>
      <ResetPasswordPage />
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('ResetPasswordPage', () => {
  it('shows an error when the reset token is missing', () => {
    renderReset('')

    expect(screen.getByRole('alert')).toHaveTextContent('missing its reset token')
  })

  it('posts the token and new password under the fields the backend expects', async () => {
    const post = vi.spyOn(client.api, 'post').mockResolvedValue(undefined)

    renderReset('?token=good-token')
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('New password'), 'new-pw-123456')
    await user.click(screen.getByRole('button', { name: 'Set password' }))

    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent('Your password is set.')
    })
    expect(post).toHaveBeenCalledWith('/api/v1/auth/reset-password/', {
      token: 'good-token',
      new_password: 'new-pw-123456',
    })
  })

  it('shows a clean error for an invalid or expired token on submit', async () => {
    vi.spyOn(client.api, 'post').mockRejectedValue(
      new ApiError(400, 'invalid_token', 'That link is invalid, expired, or has already been used.', undefined),
    )

    renderReset('?token=bad-token')
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('New password'), 'new-pw-123456')
    await user.click(screen.getByRole('button', { name: 'Set password' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        'That link is invalid, expired, or has already been used.',
      )
    })
  })
})
