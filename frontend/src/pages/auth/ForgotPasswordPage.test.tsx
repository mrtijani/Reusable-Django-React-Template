import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { ForgotPasswordPage } from './ForgotPasswordPage'
import * as client from '../../api/client'

function renderForgot() {
  return render(
    <MemoryRouter>
      <ForgotPasswordPage />
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('ForgotPasswordPage', () => {
  it('shows the same neutral message for a known address', async () => {
    vi.spyOn(client.api, 'post').mockResolvedValue(undefined)

    renderForgot()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Email'), 'known@example.com')
    await user.click(screen.getByRole('button', { name: 'Send reset link' }))

    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent(
        'If known@example.com has an account, a reset link is on its way.',
      )
    })
  })

  it('shows the identical neutral message even when the API call fails', async () => {
    // The backend always returns 204, known or unknown — but the UI must not
    // reveal a difference even if the request itself errors (e.g. network).
    vi.spyOn(client.api, 'post').mockRejectedValue(new Error('network down'))

    renderForgot()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Email'), 'unknown@example.com')
    await user.click(screen.getByRole('button', { name: 'Send reset link' }))

    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent(
        'If unknown@example.com has an account, a reset link is on its way.',
      )
    })
  })
})
