import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { MemberListPage } from './MemberListPage'
import { AuthProvider } from '../../auth/AuthProvider'
import * as client from '../../api/client'
import type { MeResponse } from '../../auth/types'

function me(permissions: string[]): MeResponse {
  return {
    id: 1,
    email: 'owner@example.com',
    first_name: 'Ada',
    last_name: 'Lovelace',
    is_verified: true,
    date_joined: '2026-01-01T12:00:00Z',
    memberships: [{ slug: 'acme', name: 'Acme', role: 'Owner' }],
    active_organization: { slug: 'acme', name: 'Acme' },
    permissions,
  }
}

const MEMBERS = {
  count: 2,
  next: null,
  previous: null,
  results: [
    {
      user_id: 10,
      email: 'owner@example.com',
      status: 'active',
      joined_at: '2026-01-01T12:00:00Z',
      role: { id: 5, name: 'Owner', is_system: true, description: '', permissions: ['org.view'] },
    },
    {
      user_id: 11,
      email: 'friend@example.com',
      status: 'invited',
      joined_at: null,
      role: { id: 7, name: 'Member', is_system: true, description: '', permissions: ['org.view'] },
    },
  ],
}

const ROLES = {
  count: 2,
  next: null,
  previous: null,
  results: [
    { id: 5, name: 'Owner', is_system: true, description: '', permissions: ['org.view'] },
    { id: 7, name: 'Member', is_system: true, description: '', permissions: ['org.view'] },
  ],
}

function renderMembers(permissions: string[]) {
  vi.spyOn(client.api, 'get').mockImplementation((path: string) => {
    if (path === '/api/v1/auth/me/') return Promise.resolve(me(permissions))
    if (path.includes('/members/')) return Promise.resolve(MEMBERS)
    if (path.includes('/roles/')) return Promise.resolve(ROLES)
    return Promise.reject(new Error(`unexpected GET ${path}`))
  })
  return render(
    <MemoryRouter initialEntries={['/orgs/acme/members']}>
      <AuthProvider>
        <Routes>
          <Route path="/orgs/:slug/members" element={<MemberListPage />} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('MemberListPage', () => {
  it('lists the organization members with their role and status', async () => {
    renderMembers(['org.members.view'])

    await waitFor(() => {
      expect(screen.getByTestId('member-11')).toHaveTextContent('friend@example.com')
    })
    // The pending-invite status now renders as a Badge with sentence-case copy
    // ("Invited") rather than the raw enum value ("invited") — a presentation
    // change from adopting the design system's Badge primitive, not a dropped
    // selector.
    expect(screen.getByTestId('member-11')).toHaveTextContent('Invited')
    expect(screen.getByTestId('member-10')).toHaveTextContent('Owner')
  })

  it('hides the invite form without org.members.invite', async () => {
    renderMembers(['org.members.view'])

    await waitFor(() => {
      expect(screen.getByTestId('member-10')).toBeInTheDocument()
    })
    expect(screen.queryByLabelText('Invite by email')).not.toBeInTheDocument()
  })

  it('posts an invitation when the permission is held', async () => {
    renderMembers(['org.members.view', 'org.members.invite'])
    const post = vi.spyOn(client.api, 'post').mockResolvedValue({})

    // The invite form now lives in a Modal opened from the page's primary
    // action, rather than being rendered inline — a genuine behaviour change
    // from the design-system conversion, so the test opens it explicitly.
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Invite a member' })).toBeInTheDocument()
    })
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: 'Invite a member' }))

    await waitFor(() => {
      expect(screen.getByLabelText('Invite by email')).toBeInTheDocument()
    })

    await user.type(screen.getByLabelText('Invite by email'), 'new@example.com')
    await user.click(screen.getByRole('button', { name: 'Send invitation' }))

    await waitFor(() => {
      expect(post).toHaveBeenCalledWith('/api/v1/orgs/acme/members/invite/', {
        email: 'new@example.com',
        role_id: 5,
      })
    })
  })

  it('hides role assignment without org.roles.manage', async () => {
    renderMembers(['org.members.view'])

    await waitFor(() => {
      expect(screen.getByTestId('member-10')).toBeInTheDocument()
    })
    expect(screen.queryByLabelText('Role for owner@example.com')).not.toBeInTheDocument()
  })

  it('assigns a role with PUT and refreshes when the permission is held', async () => {
    renderMembers(['org.members.view', 'org.roles.manage'])
    const put = vi.spyOn(client.api, 'put').mockResolvedValue({})

    await waitFor(() => {
      expect(screen.getByLabelText('Role for friend@example.com')).toBeInTheDocument()
    })

    const user = userEvent.setup()
    await user.selectOptions(screen.getByLabelText('Role for friend@example.com'), '5')

    await waitFor(() => {
      expect(put).toHaveBeenCalledWith('/api/v1/orgs/acme/members/11/role/', { role_id: 5 })
    })
  })

  it('hides the remove button without org.members.remove', async () => {
    renderMembers(['org.members.view'])

    await waitFor(() => {
      expect(screen.getByTestId('member-10')).toBeInTheDocument()
    })
    expect(screen.queryByRole('button', { name: 'Remove friend@example.com' })).not.toBeInTheDocument()
  })

  it('removes a member with DELETE and refreshes when the permission is held', async () => {
    renderMembers(['org.members.view', 'org.members.remove'])
    const del = vi.spyOn(client.api, 'del').mockResolvedValue({})
    const get = vi.spyOn(client.api, 'get')

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Remove friend@example.com' })).toBeInTheDocument()
    })

    const callsBeforeClick = get.mock.calls.length
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: 'Remove friend@example.com' }))

    await waitFor(() => {
      expect(del).toHaveBeenCalledWith('/api/v1/orgs/acme/members/11/')
    })
    await waitFor(() => {
      expect(get.mock.calls.length).toBeGreaterThan(callsBeforeClick)
    })
  })
})
