import { Link } from 'react-router'

import { useAuth } from '../../auth/AuthProvider'
import { Badge, Card, EmptyState, Field, Select, Table } from '../../design'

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
    <>
      <Card title="Active organization">
        <Field id="org-switcher" label="Active organization">
          {(props) => (
            <Select
              {...props}
              value={activeOrganization?.slug ?? ''}
              onChange={(event) => void selectOrganization(event.target.value)}
            >
              {activeOrganization === null && <option value="">Choose one…</option>}
              {memberships.map((membership) => (
                <option key={membership.slug} value={membership.slug}>
                  {membership.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </Card>

      <Card title="Your organizations">
        <Table
          caption="Your organizations"
          rows={memberships}
          rowKey={(membership) => membership.slug}
          empty={
            <EmptyState
              title="You are not a member of any organization yet"
              description="Ask an administrator to invite you, or create your own from the registration page."
            />
          }
          columns={[
            {
              key: 'name',
              header: 'Organization',
              cell: (membership) => (
                <span data-testid={`membership-${membership.slug}`}>{membership.name}</span>
              ),
            },
            { key: 'role', header: 'Role', cell: (membership) => <Badge>{membership.role}</Badge> },
            {
              key: 'actions',
              header: 'Manage',
              align: 'end',
              cell: (membership) => (
                <>
                  <Link to={`/orgs/${membership.slug}/members`}>Members</Link>
                  {' · '}
                  <Link to={`/orgs/${membership.slug}/roles`}>Roles</Link>
                </>
              ),
            },
          ]}
        />
      </Card>
    </>
  )
}
