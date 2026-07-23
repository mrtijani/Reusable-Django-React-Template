import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'

import { useAuth } from './AuthProvider'

/**
 * Keeps unauthenticated visitors off a route.
 *
 * Like usePermission, this is UX only — it saves a user from a broken screen,
 * it does not protect data. Every route it guards calls an API that enforces
 * authentication itself.
 */
export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { status } = useAuth()
  const location = useLocation()

  if (status === 'loading') {
    return <p role="status">Checking your session…</p>
  }

  if (status === 'anonymous') {
    // `state` lets the login screen send the user back where they were going.
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }

  return <>{children}</>
}
