import { Link } from 'react-router'

import { useAuth } from '../../auth/AuthProvider'

/**
 * Chooses which organization the rest of the app is scoped to.
 *
 * Switching re-hydrates from /api/v1/auth/me/ rather than filtering a cached
 * list, because permissions are org-scoped: the backend must be the one that
 * says what this user may do HERE.
 */
export function OrganizationSwitcher() {
  const { memberships, activeOrganization, selectOrganization } = useAuth()

  return (
    <main>
      <h1>Organizations</h1>

      {memberships.length === 0 && <p role="status">You are not a member of any organization yet.</p>}

      <p>
        <label htmlFor="org-switcher">Active organization</label>
        <select
          id="org-switcher"
          value={activeOrganization?.slug ?? ''}
          onChange={(event) => void selectOrganization(event.target.value)}
        >
          {activeOrganization === null && <option value="">Choose one…</option>}
          {memberships.map((membership) => (
            <option key={membership.slug} value={membership.slug}>
              {membership.name}
            </option>
          ))}
        </select>
      </p>

      <ul>
        {memberships.map((membership) => (
          <li key={membership.slug} data-testid={`membership-${membership.slug}`}>
            {membership.name} — {membership.role}
            {' · '}
            <Link to={`/orgs/${membership.slug}/members`}>Members</Link>
            {' · '}
            <Link to={`/orgs/${membership.slug}/roles`}>Roles</Link>
          </li>
        ))}
      </ul>
    </main>
  )
}
