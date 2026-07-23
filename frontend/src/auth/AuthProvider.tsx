import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'

import { api, onAuthLost, resetAuthState } from '../api/client'
import type { CurrentUser, MeResponse, Membership, OrganizationSummary, RegisterInput } from './types'

export type AuthStatus = 'loading' | 'authenticated' | 'anonymous'

export interface AuthValue {
  status: AuthStatus
  user: CurrentUser | null
  memberships: Membership[]
  /** The organization `permissions` was resolved against, or null when the
   * user has no active organization. */
  activeOrganization: OrganizationSummary | null
  permissions: string[]
  login: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
  register: (input: RegisterInput) => Promise<void>
  selectOrganization: (slug: string) => Promise<void>
  reload: () => Promise<void>
}

interface Session {
  user: CurrentUser | null
  memberships: Membership[]
  activeOrganization: OrganizationSummary | null
  permissions: string[]
}

const ANONYMOUS: Session = {
  user: null,
  memberships: [],
  activeOrganization: null,
  permissions: [],
}

const AuthContext = createContext<AuthValue | null>(null)

export function useAuth(): AuthValue {
  const value = useContext(AuthContext)
  if (value === null) throw new Error('useAuth must be used inside <AuthProvider>.')
  return value
}

function toSession(me: MeResponse): Session {
  return {
    user: {
      id: me.id,
      email: me.email,
      first_name: me.first_name,
      last_name: me.last_name,
      is_verified: me.is_verified,
      date_joined: me.date_joined,
    },
    memberships: me.memberships,
    activeOrganization: me.active_organization,
    permissions: me.permissions,
  }
}

/**
 * Holds the session for the whole app.
 *
 * The permission list held here is a COPY of what the backend resolved. It is
 * refreshed from /api/v1/auth/me/ whenever the active organization changes,
 * because permissions are org-scoped and a stale list would gate the UI against
 * the wrong organization.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [session, setSession] = useState<Session>(ANONYMOUS)

  // Shared by the mount effect and `hydrate`: applying a /me/ outcome to state
  // is the same decision in both places (authenticated session vs. "treat any
  // failure as nobody"), and is a pure function of the settled value so it
  // carries no closure over `cancelled` — each caller applies that guard itself.
  const applyMeResult = useCallback((result: { ok: true; me: MeResponse } | { ok: false }) => {
    if (result.ok) {
      setSession(toSession(result.me))
      setStatus('authenticated')
    } else {
      // Any failure to establish who you are is treated as "nobody". A
      // half-known session is worse than an anonymous one.
      setSession(ANONYMOUS)
      setStatus('anonymous')
    }
  }, [])

  const hydrate = useCallback(
    async (slug?: string) => {
      const path =
        slug === undefined ? '/api/v1/auth/me/' : `/api/v1/auth/me/?organization=${encodeURIComponent(slug)}`
      try {
        const me = await api.get<MeResponse>(path)
        applyMeResult({ ok: true, me })
      } catch {
        applyMeResult({ ok: false })
      }
    },
    [applyMeResult],
  )

  useEffect(() => {
    // Fetch and setState inline here rather than delegating to `hydrate`: an
    // effect body should only ever set state from a callback reacting to an
    // external event (the response arriving, or the effect being torn down),
    // never by invoking a function that sets state synchronously in its own
    // body. `cancelled` covers the case where the provider unmounts (or, in
    // strict mode, the effect re-runs) before the request settles.
    let cancelled = false
    api.get<MeResponse>('/api/v1/auth/me/').then(
      (me) => {
        if (cancelled) return
        applyMeResult({ ok: true, me })
      },
      () => {
        if (cancelled) return
        applyMeResult({ ok: false })
      },
    )
    return () => {
      cancelled = true
    }
  }, [applyMeResult])

  useEffect(() => {
    // onAuthLost listeners are not cleared by resetAuthState, so this
    // subscription must unsubscribe itself on unmount — otherwise a listener
    // from a torn-down provider (e.g. between tests) would still fire.
    const unsubscribe = onAuthLost(() => {
      setSession(ANONYMOUS)
      setStatus('anonymous')
    })
    return unsubscribe
  }, [])

  const login = useCallback(
    async (email: string, password: string) => {
      // An anonymous boot request legitimately 401s and latches the client's
      // "session ended" flag. Clear it, or the very next call would skip its
      // refresh.
      resetAuthState()
      await api.post('/api/v1/auth/login/', { email, password })
      await hydrate()
    },
    [hydrate],
  )

  const logout = useCallback(async () => {
    try {
      await api.post('/api/v1/auth/logout/')
    } finally {
      // The server blacklists the refresh token and clears the cookies. Even if
      // that call fails, the local session is over as far as this tab is
      // concerned.
      setSession(ANONYMOUS)
      setStatus('anonymous')
    }
  }, [])

  const register = useCallback(async (input: RegisterInput) => {
    resetAuthState()
    // The backend's RegisterSerializer requires first/last name and an
    // organization name — the caller names their own organization and becomes
    // its Owner (api/v1/auth/registration.py).
    await api.post('/api/v1/auth/register/', {
      email: input.email,
      password: input.password,
      first_name: input.firstName,
      last_name: input.lastName,
      organization_name: input.organizationName,
    })
    // Registration does not log you in — the account is inactive until the
    // email address is verified (Task 3).
  }, [])

  const selectOrganization = useCallback(
    async (slug: string) => {
      await hydrate(slug)
    },
    [hydrate],
  )

  const value = useMemo<AuthValue>(
    () => ({
      status,
      user: session.user,
      memberships: session.memberships,
      activeOrganization: session.activeOrganization,
      permissions: session.permissions,
      login,
      logout,
      register,
      selectOrganization,
      reload: hydrate,
    }),
    [status, session, login, logout, register, selectOrganization, hydrate],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
