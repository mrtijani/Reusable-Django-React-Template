import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter, Route, Routes } from 'react-router'

import { AuthProvider } from './AuthProvider'
import { ProtectedRoute } from './ProtectedRoute'
import * as client from '../api/client'
import { ApiError } from '../api/client'
import type { MeResponse } from './types'

const ME: MeResponse = {
  id: 1,
  email: 'a@example.com',
  first_name: 'Ada',
  last_name: 'Lovelace',
  is_verified: true,
  date_joined: '2026-01-01T12:00:00Z',
  memberships: [{ slug: 'acme', name: 'Acme', role: 'Owner' }],
  active_organization: { slug: 'acme', name: 'Acme' },
  permissions: ['org.view'],
}

function renderProtected() {
  return render(
    <MemoryRouter initialEntries={['/dashboard']}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<p data-testid="login-screen">Login</p>} />
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <p data-testid="dashboard">Dashboard</p>
              </ProtectedRoute>
            }
          />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('ProtectedRoute', () => {
  it('does not redirect while the session is still loading', () => {
    vi.spyOn(client.api, 'get').mockReturnValue(new Promise(() => {}))

    renderProtected()

    expect(screen.queryByTestId('login-screen')).not.toBeInTheDocument()
    expect(screen.queryByTestId('dashboard')).not.toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Checking your session…')
  })

  it('redirects an unauthenticated user to /login', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))

    renderProtected()

    await waitFor(() => {
      expect(screen.getByTestId('login-screen')).toBeInTheDocument()
    })
    expect(screen.queryByTestId('dashboard')).not.toBeInTheDocument()
  })

  it('renders the protected children for an authenticated user', async () => {
    vi.spyOn(client.api, 'get').mockResolvedValue(ME)

    renderProtected()

    await waitFor(() => {
      expect(screen.getByTestId('dashboard')).toBeInTheDocument()
    })
    expect(screen.queryByTestId('login-screen')).not.toBeInTheDocument()
  })
})
