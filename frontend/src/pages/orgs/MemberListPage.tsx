import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useParams } from 'react-router'

import { ApiError } from '../../api/client'
import { assignRole, inviteMember, listMembers, listRoles, removeMember } from '../../api/orgs'
import type { MemberRow, RoleRow } from '../../api/orgs'
import { usePermission } from '../../auth/usePermission'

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
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRoleId, setInviteRoleId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  async function refresh() {
    try {
      const data = await fetchMemberData(slug)
      setMembers(data.members)
      setRoles(data.roles)
      setInviteRoleId((current) => current ?? data.roles[0]?.id ?? null)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not load this organization.')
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
      },
      (caught: unknown) => {
        if (cancelled) return
        setError(caught instanceof ApiError ? caught.message : 'Could not load this organization.')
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

  return (
    <main>
      <h1>Members of {slug}</h1>
      <p>
        <Link to="/orgs">All organizations</Link>
        {' · '}
        <Link to={`/orgs/${slug}/roles`}>Roles</Link>
      </p>

      {error !== null && <p role="alert">{error}</p>}

      <ul>
        {members.map((member) => (
          <li key={member.user_id} data-testid={`member-${member.user_id}`}>
            {member.email} — {member.role.name} ({member.status}){' '}
            {mayManageRoles && (
              <>
                <label htmlFor={`role-${member.user_id}`}>Role for {member.email}</label>
                <select
                  id={`role-${member.user_id}`}
                  value={member.role.id}
                  onChange={(event) => void handleRoleChange(member.user_id, Number(event.target.value))}
                >
                  {roles.map((role) => (
                    <option key={role.id} value={role.id}>
                      {role.name}
                    </option>
                  ))}
                </select>
              </>
            )}
            {mayRemove && (
              <button type="button" onClick={() => void handleRemove(member.user_id)}>
                Remove {member.email}
              </button>
            )}
          </li>
        ))}
      </ul>

      {/* Hidden without the permission — a UX affordance. HasOrgPermission
          rejects the request regardless of whether this form was rendered. */}
      {mayInvite && (
        <form onSubmit={handleInvite} noValidate>
          <h2>Invite a member</h2>
          <p>
            <label htmlFor="invite-email">Invite by email</label>
            <input
              id="invite-email"
              name="email"
              type="email"
              required
              value={inviteEmail}
              onChange={(event) => setInviteEmail(event.target.value)}
            />
          </p>
          <p>
            <label htmlFor="invite-role">Invite as role</label>
            <select
              id="invite-role"
              value={inviteRoleId ?? ''}
              onChange={(event) => setInviteRoleId(Number(event.target.value))}
            >
              {roles.map((role) => (
                <option key={role.id} value={role.id}>
                  {role.name}
                </option>
              ))}
            </select>
          </p>
          <button type="submit" disabled={pending || inviteRoleId === null}>
            {pending ? 'Sending…' : 'Send invitation'}
          </button>
        </form>
      )}
    </main>
  )
}
