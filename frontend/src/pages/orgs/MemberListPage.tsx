import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useParams } from 'react-router'

import { ApiError } from '../../api/client'
import { assignRole, inviteMember, listMembers, listRoles, removeMember } from '../../api/orgs'
import type { MemberRow, RoleRow } from '../../api/orgs'
import { usePermission } from '../../auth/usePermission'
import { Alert, Badge, Button, Card, EmptyState, Field, Input, Modal, Select, Skeleton, Table } from '../../design'
import type { Column } from '../../design'

/**
 * Fetches only — no setState — so it can be shared between the mount effect
 * (which must guard against setting state after an unmount/re-run) and the
 * post-action refreshes (which run from event handlers, not an effect).
 */
async function fetchMemberData(slug: string): Promise<{ members: MemberRow[]; roles: RoleRow[] }> {
  const [memberPage, rolePage] = await Promise.all([listMembers(slug), listRoles(slug)])
  return { members: memberPage.results, roles: rolePage.results }
}

export function MemberListPage() {
  const { slug = '' } = useParams<{ slug: string }>()

  const mayInvite = usePermission('org.members.invite')
  const mayRemove = usePermission('org.members.remove')
  // Assigning a role is gated on org.roles.manage, not a members-specific
  // permission: deciding what a role means and deciding who holds it are the
  // same power (see MemberRoleView on the backend).
  const mayManageRoles = usePermission('org.roles.manage')

  const [members, setMembers] = useState<MemberRow[]>([])
  const [roles, setRoles] = useState<RoleRow[]>([])
  const [status, setStatus] = useState<'loading' | 'loaded' | 'error'>('loading')
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRoleId, setInviteRoleId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const [showInvite, setShowInvite] = useState(false)

  async function refresh() {
    try {
      const data = await fetchMemberData(slug)
      setMembers(data.members)
      setRoles(data.roles)
      setInviteRoleId((current) => current ?? data.roles[0]?.id ?? null)
      setStatus('loaded')
      setError(null)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not load this organization.')
      setStatus('error')
    }
  }

  useEffect(() => {
    let cancelled = false
    fetchMemberData(slug).then(
      (data) => {
        if (cancelled) return
        setMembers(data.members)
        setRoles(data.roles)
        setInviteRoleId((current) => current ?? data.roles[0]?.id ?? null)
        setStatus('loaded')
      },
      (caught: unknown) => {
        if (cancelled) return
        setError(caught instanceof ApiError ? caught.message : 'Could not load this organization.')
        setStatus('error')
      },
    )
    return () => {
      cancelled = true
    }
  }, [slug])

  async function handleInvite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (inviteRoleId === null) return
    setError(null)
    setPending(true)
    try {
      await inviteMember(slug, inviteEmail, inviteRoleId)
      setInviteEmail('')
      setShowInvite(false)
      await refresh()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not send that invitation.')
    } finally {
      setPending(false)
    }
  }

  async function handleRoleChange(userId: number, roleId: number) {
    setError(null)
    try {
      await assignRole(slug, userId, roleId)
      await refresh()
    } catch (caught) {
      // The backend refuses to strip the last active Owner (Task 12). Surfacing
      // its message verbatim is correct: the rule lives there, not here.
      setError(caught instanceof ApiError ? caught.message : 'Could not change that role.')
    }
  }

  async function handleRemove(userId: number) {
    setError(null)
    try {
      await removeMember(slug, userId)
      await refresh()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not remove that member.')
    }
  }

  const memberColumn: Column<MemberRow> = {
    key: 'member',
    header: 'Member',
    cell: (member) => (
      <span data-testid={`member-${member.user_id}`}>
        {member.email} <Badge>{member.role.name}</Badge>
        {member.status === 'invited' && (
          <>
            {' '}
            <Badge tone="warning">Invited</Badge>
          </>
        )}
      </span>
    ),
  }

  const roleColumn: Column<MemberRow> = {
    key: 'role',
    header: 'Role',
    cell: (member) => (
      <Field id={`role-${member.user_id}`} label={`Role for ${member.email}`}>
        {(props) => (
          <Select
            {...props}
            value={member.role.id}
            onChange={(event) => void handleRoleChange(member.user_id, Number(event.target.value))}
          >
            {roles.map((role) => (
              <option key={role.id} value={role.id}>
                {role.name}
              </option>
            ))}
          </Select>
        )}
      </Field>
    ),
  }

  const actionsColumn: Column<MemberRow> = {
    key: 'actions',
    header: 'Manage',
    align: 'end',
    cell: (member) => (
      <Button variant="danger" size="sm" onClick={() => void handleRemove(member.user_id)}>
        Remove {member.email}
      </Button>
    ),
  }

  const columns: Column<MemberRow>[] = [
    memberColumn,
    ...(mayManageRoles ? [roleColumn] : []),
    ...(mayRemove ? [actionsColumn] : []),
  ]

  return (
    <>
      <Card
        title={`Members of ${slug}`}
        actions={
          // Suppressed while the list is empty: the EmptyState below already
          // offers the same invite affordance, and the design direction
          // allows only one primary action per screen.
          mayInvite && members.length > 0 && (
            <Button variant="primary" onClick={() => setShowInvite(true)}>
              Invite a member
            </Button>
          )
        }
      >
        <p>
          <Link to="/orgs">All organizations</Link>
          {' · '}
          <Link to={`/orgs/${slug}/roles`}>Roles</Link>
        </p>

        {error !== null && (
          <Alert tone="danger" onRetry={() => void refresh()}>
            {error}
          </Alert>
        )}

        {status === 'loading' && <Skeleton lines={5} />}

        {status === 'loaded' && (
          <Table
            caption="Members"
            rows={members}
            rowKey={(member) => String(member.user_id)}
            empty={
              <EmptyState
                title="No members yet"
                description="Invite someone to get this organization started."
                action={mayInvite ? { label: 'Invite a member', onClick: () => setShowInvite(true) } : undefined}
              />
            }
            columns={columns}
          />
        )}
      </Card>

      <Modal
        open={showInvite}
        onClose={() => setShowInvite(false)}
        title="Invite a member"
        footer={
          <>
            <Button variant="secondary" onClick={() => setShowInvite(false)}>
              Cancel
            </Button>
            {/* The submit button lives in the footer, outside the <form>, so it
                is associated back to the form via the `form` attribute rather
                than DOM nesting — this preserves native form-submit behaviour
                (including Enter-to-submit from within the fields). */}
            <Button
              type="submit"
              form="invite-member-form"
              variant="primary"
              loading={pending}
              disabled={inviteRoleId === null}
            >
              Send invitation
            </Button>
          </>
        }
      >
        {/* Hidden without the permission — a UX affordance. HasOrgPermission
            rejects the request regardless of whether this form was rendered. */}
        <form id="invite-member-form" onSubmit={handleInvite} noValidate>
          <Field id="invite-email" label="Invite by email" required>
            {(props) => (
              <Input
                {...props}
                name="email"
                type="email"
                autoComplete="email"
                value={inviteEmail}
                onChange={(event) => setInviteEmail(event.target.value)}
              />
            )}
          </Field>

          <Field id="invite-role" label="Invite as role">
            {(props) => (
              <Select
                {...props}
                value={inviteRoleId ?? ''}
                onChange={(event) => setInviteRoleId(Number(event.target.value))}
              >
                {roles.map((role) => (
                  <option key={role.id} value={role.id}>
                    {role.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        </form>
      </Modal>
    </>
  )
}
