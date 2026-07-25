import { Outlet, useLocation, useNavigate } from 'react-router'

import { useAuth } from '../auth/AuthProvider'
import { usePermission } from '../auth/usePermission'
import { AppShell, DropdownMenu } from '../design'
import type { NavItem } from '../design'
import { NotificationBell } from '../notifications/NotificationBell'
import { ThemeToggle } from '../theme/ThemeToggle'
import styles from './AuthenticatedLayout.module.css'

export function AuthenticatedLayout() {
  const { user, activeOrganization, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const canViewBilling = usePermission('billing.view')

  const slug = activeOrganization?.slug
  const items: NavItem[] = [
    { key: 'home', label: 'Overview', to: '/' },
    { key: 'orgs', label: 'Organizations', to: '/orgs' },
    ...(slug === undefined
      ? []
      : [
          { key: 'members', label: 'Members', to: `/orgs/${slug}/members` },
          { key: 'roles', label: 'Roles', to: `/orgs/${slug}/roles` },
          // Hiding this is a UX affordance. The backend enforces billing.view
          // regardless of what the navigation shows.
          ...(canViewBilling ? [{ key: 'billing', label: 'Billing', to: `/orgs/${slug}/billing` }] : []),
        ]),
  ]

  const nav = items.map((item) => ({ ...item, current: item.to === location.pathname }))

  return (
    <AppShell
      brand={activeOrganization?.name ?? 'Application'}
      nav={nav}
      headerActions={
        <>
          <NotificationBell />
          <ThemeToggle />
          <DropdownMenu
            label={
              <span className={styles.accountLabel} title={user?.email ?? undefined}>
                {user?.email ?? 'Account'}
              </span>
            }
            items={[
              { key: 'orgs', label: 'Switch organization', onSelect: () => void navigate('/orgs') },
              { key: 'prefs', label: 'Notification preferences', onSelect: () => void navigate('/notifications/preferences') },
              { key: 'signout', label: 'Sign out', onSelect: () => void logout() },
            ]}
          />
        </>
      }
    >
      <Outlet />
    </AppShell>
  )
}
