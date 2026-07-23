import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AuthProvider } from './auth/AuthProvider'
import { ProtectedRoute } from './auth/ProtectedRoute'
import { HomePage } from './pages/HomePage'
import * as client from './api/client'
import { ApiError } from './api/client'
import * as healthApi from './api/health'
import type { MeResponse } from './auth/types'

// Shape mirrors backend/api/v1/auth/serializers.py::user_payload exactly —
// flat, no `user` wrapper.
const ME: MeResponse = {
  id: 1,
  email: 'a@example.com',
  first_name: 'Ada',
  last_name: 'Lovelace',
  is_verified: true,
  date_joined: '2026-01-01T12:00:00Z',
  memberships: [],
  active_organization: null,
  permissions: [],
}

function renderHome() {
  return render(
    <MemoryRouter initialEntries={['/']}>
      <AuthProvider>
        <ProtectedRoute>
          <HomePage />
        </ProtectedRoute>
      </AuthProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('HomePage', () => {
  it('renders each component status once the report loads', async () => {
    vi.spyOn(client.api, 'get').mockResolvedValue(ME)
    vi.spyOn(healthApi, 'fetchHealth').mockResolvedValue({
      healthy: true,
      components: { database: true, redis: true, celery: true },
    })

    renderHome()

    await waitFor(() => {
      expect(screen.getByTestId('component-database')).toHaveTextContent('up')
    })
    expect(screen.getByTestId('component-redis')).toHaveTextContent('up')
    expect(screen.getByTestId('component-celery')).toHaveTextContent('up')
    expect(screen.getByTestId('overall-status')).toHaveTextContent('Healthy')
    expect(screen.getByTestId('signed-in-as')).toHaveTextContent('a@example.com')
  })

  it('shows which component is down when the system is degraded', async () => {
    vi.spyOn(client.api, 'get').mockResolvedValue(ME)
    vi.spyOn(healthApi, 'fetchHealth').mockResolvedValue({
      healthy: false,
      components: { database: true, redis: false, celery: true },
    })

    renderHome()

    await waitFor(() => {
      expect(screen.getByTestId('component-redis')).toHaveTextContent('down')
    })
    expect(screen.getByTestId('overall-status')).toHaveTextContent('Degraded')
  })

  it('shows an error state when the backend is unreachable', async () => {
    vi.spyOn(client.api, 'get').mockResolvedValue(ME)
    vi.spyOn(healthApi, 'fetchHealth').mockRejectedValue(new Error('network down'))

    renderHome()

    await waitFor(() => {
      expect(screen.getByTestId('overall-status')).toHaveTextContent('Unreachable')
    })
  })

  it('does not render the protected page for an anonymous visitor', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))

    renderHome()

    await waitFor(() => {
      expect(screen.queryByTestId('overall-status')).not.toBeInTheDocument()
    })
  })
})
