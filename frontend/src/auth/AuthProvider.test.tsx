import { act, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AuthProvider, useAuth } from './AuthProvider'
import { usePermission } from './usePermission'
import * as client from '../api/client'
import { ApiError } from '../api/client'
import type { MeResponse } from './types'

// Shape mirrors backend/api/v1/auth/serializers.py::user_payload exactly —
// flat, no `user` wrapper, `active_organization` is an object or null.
const ME: MeResponse = {
  id: 1,
  email: 'a@example.com',
  first_name: 'Ada',
  last_name: 'Lovelace',
  is_verified: true,
  date_joined: '2026-01-01T12:00:00Z',
  memberships: [
    { slug: 'acme', name: 'Acme', role: 'Owner' },
    { slug: 'globex', name: 'Globex', role: 'Member' },
  ],
  active_organization: { slug: 'acme', name: 'Acme' },
  permissions: ['org.view', 'org.members.invite'],
}

function Probe() {
  const { status, user, activeOrganization } = useAuth()
  const mayInvite = usePermission('org.members.invite')
  const mayDelete = usePermission('org.delete')
  return (
    <div>
      <span data-testid="status">{status}</span>
      <span data-testid="email">{user?.email ?? '-'}</span>
      <span data-testid="org">{activeOrganization?.slug ?? '-'}</span>
      <span data-testid="may-invite">{String(mayInvite)}</span>
      <span data-testid="may-delete">{String(mayDelete)}</span>
    </div>
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('AuthProvider', () => {
  it('hydrates the session from /api/v1/auth/me/ on mount', async () => {
    const get = vi.spyOn(client.api, 'get').mockResolvedValue(ME)

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )

    await waitFor(() => {
      expect(screen.getByTestId('status')).toHaveTextContent('authenticated')
    })
    expect(get).toHaveBeenCalledWith('/api/v1/auth/me/')
    expect(screen.getByTestId('email')).toHaveTextContent('a@example.com')
    expect(screen.getByTestId('org')).toHaveTextContent('acme')
  })

  it('lands on anonymous when the boot request is unauthenticated', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )

    await waitFor(() => {
      expect(screen.getByTestId('status')).toHaveTextContent('anonymous')
    })
    expect(screen.getByTestId('email')).toHaveTextContent('-')
  })

  it('reports only the permissions the backend resolved', async () => {
    vi.spyOn(client.api, 'get').mockResolvedValue(ME)

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )

    await waitFor(() => {
      expect(screen.getByTestId('may-invite')).toHaveTextContent('true')
    })
    expect(screen.getByTestId('may-delete')).toHaveTextContent('false')
  })

  it('grants nothing while the session is still loading', () => {
    vi.spyOn(client.api, 'get').mockReturnValue(new Promise(() => {}))

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )

    expect(screen.getByTestId('status')).toHaveTextContent('loading')
    expect(screen.getByTestId('may-invite')).toHaveTextContent('false')
  })

  it('re-hydrates with ?organization= and updates permissions when switching org', async () => {
    const get = vi.spyOn(client.api, 'get').mockResolvedValueOnce(ME).mockResolvedValueOnce({
      ...ME,
      active_organization: { slug: 'globex', name: 'Globex' },
      permissions: ['org.view'],
    })

    function SwitchProbe() {
      const { status, activeOrganization, selectOrganization } = useAuth()
      const mayInvite = usePermission('org.members.invite')
      return (
        <div>
          <span data-testid="status">{status}</span>
          <span data-testid="org">{activeOrganization?.slug ?? '-'}</span>
          <span data-testid="may-invite">{String(mayInvite)}</span>
          <button onClick={() => void selectOrganization('globex')}>switch</button>
        </div>
      )
    }

    render(
      <AuthProvider>
        <SwitchProbe />
      </AuthProvider>,
    )

    await waitFor(() => {
      expect(screen.getByTestId('org')).toHaveTextContent('acme')
    })

    screen.getByText('switch').click()

    await waitFor(() => {
      expect(screen.getByTestId('org')).toHaveTextContent('globex')
    })
    expect(get).toHaveBeenCalledWith('/api/v1/auth/me/?organization=globex')
    expect(screen.getByTestId('may-invite')).toHaveTextContent('false')
  })

  it('posts the register input as snake_case fields', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))
    const post = vi.spyOn(client.api, 'post').mockResolvedValue({})

    function RegisterProbe() {
      const { register } = useAuth()
      return (
        <button
          onClick={() =>
            void register({
              email: 'a@example.com',
              password: 'pw-123456',
              firstName: 'Ada',
              lastName: 'Lovelace',
              organizationName: 'Analytical Engines',
            })
          }
        >
          register
        </button>
      )
    }

    render(
      <AuthProvider>
        <RegisterProbe />
      </AuthProvider>,
    )

    screen.getByText('register').click()

    await waitFor(() => {
      expect(post).toHaveBeenCalledWith('/api/v1/auth/register/', {
        email: 'a@example.com',
        password: 'pw-123456',
        first_name: 'Ada',
        last_name: 'Lovelace',
        organization_name: 'Analytical Engines',
      })
    })
  })

  it('clears the session when onAuthLost fires', async () => {
    vi.spyOn(client.api, 'get').mockResolvedValue(ME)
    let fireAuthLost: (() => void) | undefined
    vi.spyOn(client, 'onAuthLost').mockImplementation((listener) => {
      fireAuthLost = listener
      return () => {
        fireAuthLost = undefined
      }
    })

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )

    await waitFor(() => {
      expect(screen.getByTestId('status')).toHaveTextContent('authenticated')
    })

    expect(fireAuthLost).toBeDefined()
    act(() => {
      fireAuthLost?.()
    })

    await waitFor(() => {
      expect(screen.getByTestId('status')).toHaveTextContent('anonymous')
    })
    expect(screen.getByTestId('email')).toHaveTextContent('-')
  })
})
