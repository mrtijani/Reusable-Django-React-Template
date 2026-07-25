import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { RoleEditorPage } from './RoleEditorPage'
import { AuthProvider } from '../../auth/AuthProvider'
import * as client from '../../api/client'
import type { MeResponse } from '../../auth/types'

const ME: MeResponse = {
  id: 1,
  email: 'owner@example.com',
  first_name: 'Ada',
  last_name: 'Lovelace',
  is_verified: true,
  date_joined: '2026-01-01T12:00:00Z',
  memberships: [{ slug: 'acme', name: 'Acme', role: 'Owner' }],
  active_organization: { slug: 'acme', name: 'Acme' },
  permissions: ['org.roles.view', 'org.roles.manage'],
}

const CATALOGUE = [
  { permission: 'org.view', label: 'View the organization' },
  { permission: 'org.members.invite', label: 'Invite members' },
  { permission: 'org.roles.manage', label: 'Create and edit roles' },
]

const ROLES = {
  count: 2,
  next: null,
  previous: null,
  results: [
    { id: 5, name: 'Owner', is_system: true, description: '', permissions: CATALOGUE.map((p) => p.permission) },
    { id: 9, name: 'Support', is_system: false, description: '', permissions: ['org.view'] },
  ],
}

function renderRoles() {
  vi.spyOn(client.api, 'get').mockImplementation((path: string) => {
    if (path === '/api/v1/auth/me/') return Promise.resolve(ME)
    if (path === '/api/v1/orgs/permissions/') return Promise.resolve({ permissions: CATALOGUE })
    if (path.includes('/roles/')) return Promise.resolve(ROLES)
    return Promise.reject(new Error(`unexpected GET ${path}`))
  })
  return render(
    <MemoryRouter initialEntries={['/orgs/acme/roles']}>
      <AuthProvider>
        <Routes>
          <Route path="/orgs/:slug/roles" element={<RoleEditorPage />} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('RoleEditorPage', () => {
  it('renders the permission catalogue as checkboxes for the selected role', async () => {
    renderRoles()

    await waitFor(() => {
      expect(screen.getByLabelText('org.view — View the organization')).toBeChecked()
    })
    expect(screen.getByLabelText('org.members.invite — Invite members')).not.toBeChecked()
  })

  it('refuses to edit a system role', async () => {
    renderRoles()
    const user = userEvent.setup()

    await waitFor(() => {
      expect(screen.getByLabelText('Role')).toBeInTheDocument()
    })
    await user.selectOptions(screen.getByLabelText('Role'), '5')

    expect(screen.getByLabelText('org.view — View the organization')).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Save permissions' })).toBeDisabled()
  })

  it('patches the selected permissions for a custom role via PUT', async () => {
    renderRoles()
    const put = vi.spyOn(client.api, 'put').mockResolvedValue({})
    const user = userEvent.setup()

    await waitFor(() => {
      expect(screen.getByLabelText('org.members.invite — Invite members')).toBeInTheDocument()
    })
    await user.click(screen.getByLabelText('org.members.invite — Invite members'))
    await user.click(screen.getByRole('button', { name: 'Save permissions' }))

    await waitFor(() => {
      expect(put).toHaveBeenCalledWith('/api/v1/orgs/acme/roles/9/', {
        permissions: ['org.view', 'org.members.invite'],
      })
    })
  })

  it('surfaces a backend error code as a readable message', async () => {
    renderRoles()
    vi.spyOn(client.api, 'put').mockRejectedValue(
      new client.ApiError(409, 'system_role_immutable', 'System roles cannot be modified.', undefined),
    )
    const user = userEvent.setup()

    await waitFor(() => {
      expect(screen.getByLabelText('org.members.invite — Invite members')).toBeInTheDocument()
    })
    await user.click(screen.getByLabelText('org.members.invite — Invite members'))
    await user.click(screen.getByRole('button', { name: 'Save permissions' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('System roles cannot be modified.')
    })
  })

  it('deletes the selected custom role with DELETE and refreshes after confirming', async () => {
    renderRoles()
    const del = vi.spyOn(client.api, 'del').mockResolvedValue({})
    const get = vi.spyOn(client.api, 'get')
    const user = userEvent.setup()

    await waitFor(() => {
      expect(screen.getByLabelText('Role')).toBeInTheDocument()
    })
    // Support (id 9) is the non-system role and is selected by default
    // (applyRoleData prefers the first editable role), so its "Delete this
    // role" action is available without switching roles.
    await user.click(screen.getByRole('button', { name: 'Delete this role' }))

    await waitFor(() => {
      expect(screen.getByRole('dialog', { name: 'Delete this role?' })).toBeInTheDocument()
    })

    const callsBeforeClick = get.mock.calls.length
    const dialog = screen.getByRole('dialog', { name: 'Delete this role?' })
    await user.click(within(dialog).getByRole('button', { name: 'Delete this role' }))

    await waitFor(() => {
      expect(del).toHaveBeenCalledWith('/api/v1/orgs/acme/roles/9/')
    })
    await waitFor(() => {
      expect(screen.queryByRole('dialog', { name: 'Delete this role?' })).not.toBeInTheDocument()
    })
    await waitFor(() => {
      expect(get.mock.calls.length).toBeGreaterThan(callsBeforeClick)
    })
  })
})
