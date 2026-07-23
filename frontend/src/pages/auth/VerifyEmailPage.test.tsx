import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { VerifyEmailPage } from './VerifyEmailPage'
import * as client from '../../api/client'
import { ApiError } from '../../api/client'

function renderVerify(search: string) {
  return render(
    <MemoryRouter initialEntries={[`/verify${search}`]}>
      <VerifyEmailPage />
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('VerifyEmailPage', () => {
  it('posts the token from the query string and shows success', async () => {
    const post = vi.spyOn(client.api, 'post').mockResolvedValue({})

    renderVerify('?token=good-token')

    await waitFor(() => {
      expect(screen.getByTestId('verify-result')).toHaveTextContent('confirmed')
    })
    expect(post).toHaveBeenCalledWith('/api/v1/auth/verify-email/', { token: 'good-token' })
  })

  it('shows a clean error for an invalid or expired token', async () => {
    vi.spyOn(client.api, 'post').mockRejectedValue(
      new ApiError(400, 'invalid_token', 'That link is invalid, expired, or has already been used.', undefined),
    )

    renderVerify('?token=bad-token')

    await waitFor(() => {
      expect(screen.getByTestId('verify-result')).toHaveTextContent(
        'That link is invalid, expired, or has already been used.',
      )
    })
  })

  it('shows an error when the token is missing entirely', async () => {
    renderVerify('')

    await waitFor(() => {
      expect(screen.getByTestId('verify-result')).toHaveTextContent('missing')
    })
  })
})
