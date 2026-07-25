import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { ThemeProvider } from '../theme/ThemeProvider'
import { AuthenticatedLayout } from './AuthenticatedLayout'

vi.mock('../auth/AuthProvider', () => ({
  useAuth: () => ({
    user: { email: 'ada@example.com' },
    memberships: [{ slug: 'acme', name: 'Acme', role: 'Owner' }],
    activeOrganization: { slug: 'acme', name: 'Acme' },
    logout: vi.fn(),
  }),
}))

// A hoisted, mutable mock (rather than vi.doMock) so the last test can flip
// the return value for a single render: AuthenticatedLayout is a static
// import at the top of this file, so vi.doMock's registry swap would arrive
// too late to affect a module that was already resolved.
const usePermissionMock = vi.hoisted(() => vi.fn(() => true))
vi.mock('../auth/usePermission', () => ({ usePermission: usePermissionMock }))

function renderAt(path: string) {
  return render(
    <ThemeProvider>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route element={<AuthenticatedLayout />}>
            <Route path="/" element={<p>home content</p>} />
            <Route path="/orgs" element={<p>orgs content</p>} />
          </Route>
        </Routes>
      </MemoryRouter>
    </ThemeProvider>,
  )
}

describe('AuthenticatedLayout', () => {
  it('renders the routed child inside the shell', () => {
    renderAt('/')
    expect(screen.getByRole('main')).toHaveTextContent('home content')
  })

  it('marks the nav item matching the current route as current', () => {
    renderAt('/orgs')
    expect(screen.getByRole('link', { name: 'Organizations' })).toHaveAttribute('aria-current', 'page')
  })

  it('shows the signed-in user and a theme toggle in the header', () => {
    renderAt('/')
    expect(screen.getByTestId('theme-toggle')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /ada@example.com/ })).toBeInTheDocument()
  })

  it('hides billing navigation from a user without the permission', () => {
    usePermissionMock.mockReturnValueOnce(false)
    renderAt('/')
    // Route protection is the backend's job; this is a UX affordance only.
    expect(screen.queryByRole('link', { name: 'Billing' })).not.toBeInTheDocument()
  })
})
