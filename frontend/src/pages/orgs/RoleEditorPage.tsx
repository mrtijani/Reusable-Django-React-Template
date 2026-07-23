import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useParams } from 'react-router'

import { ApiError } from '../../api/client'
import { createRole, fetchPermissionCatalogue, listRoles, setRolePermissions } from '../../api/orgs'
import type { PermissionDescriptor, RoleRow } from '../../api/orgs'
import { usePermission } from '../../auth/usePermission'

/**
 * Fetches only — no setState — so it can be shared between the mount effect
 * (which must guard against setting state after an unmount/re-run) and the
 * post-action refreshes (which run from event handlers, not an effect).
 */
async function fetchRoleData(
  slug: string,
): Promise<{ roles: RoleRow[]; catalogue: PermissionDescriptor[] }> {
  const [rolePage, permissions] = await Promise.all([listRoles(slug), fetchPermissionCatalogue()])
  return { roles: rolePage.results, catalogue: permissions }
}

export function RoleEditorPage() {
  const { slug = '' } = useParams<{ slug: string }>()
  const mayManage = usePermission('org.roles.manage')

  const [roles, setRoles] = useState<RoleRow[]>([])
  const [catalogue, setCatalogue] = useState<PermissionDescriptor[]>([])
  const [selectedRoleId, setSelectedRoleId] = useState<number | null>(null)
  const [selected, setSelected] = useState<string[]>([])
  const [newRoleName, setNewRoleName] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const [saved, setSaved] = useState(false)

  function applyRoleData(data: { roles: RoleRow[]; catalogue: PermissionDescriptor[] }) {
    setRoles(data.roles)
    setCatalogue(data.catalogue)
    // Default to the first role a product can actually edit, so the screen
    // opens on something useful rather than on a locked system role.
    const editable = data.roles.find((role) => !role.is_system) ?? data.roles[0]
    if (editable !== undefined) {
      setSelectedRoleId(editable.id)
      setSelected(editable.permissions)
    }
  }

  async function refresh() {
    try {
      applyRoleData(await fetchRoleData(slug))
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not load roles.')
    }
  }

  useEffect(() => {
    let cancelled = false
    fetchRoleData(slug).then(
      (data) => {
        if (cancelled) return
        applyRoleData(data)
      },
      (caught: unknown) => {
        if (cancelled) return
        setError(caught instanceof ApiError ? caught.message : 'Could not load roles.')
      },
    )
    return () => {
      cancelled = true
    }
  }, [slug])

  const selectedRole = roles.find((role) => role.id === selectedRoleId) ?? null
  // System roles (Owner/Admin/Member) are immutable — the backend raises
  // SystemRoleImmutable if asked to change one, so the editor does not offer
  // the control at all rather than let a save round-trip fail.
  const locked = selectedRole === null || selectedRole.is_system || !mayManage

  function handleSelectRole(roleId: number) {
    const role = roles.find((candidate) => candidate.id === roleId)
    setSelectedRoleId(roleId)
    setSelected(role?.permissions ?? [])
    setSaved(false)
  }

  function toggle(code: string) {
    setSaved(false)
    setSelected((current) => (current.includes(code) ? current.filter((item) => item !== code) : [...current, code]))
  }

  async function handleSave() {
    if (selectedRoleId === null) return
    setError(null)
    setPending(true)
    try {
      // Sent in catalogue order so the request body is stable and diffable.
      const ordered = catalogue.map((permission) => permission.permission).filter((code) => selected.includes(code))
      await setRolePermissions(slug, selectedRoleId, ordered)
      setSaved(true)
      await refresh()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not save those permissions.')
    } finally {
      setPending(false)
    }
  }

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setPending(true)
    try {
      const role = await createRole(slug, newRoleName)
      setNewRoleName('')
      await refresh()
      handleSelectRole(role.id)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not create that role.')
    } finally {
      setPending(false)
    }
  }

  return (
    <main>
      <h1>Roles in {slug}</h1>
      <p>
        <Link to="/orgs">All organizations</Link>
        {' · '}
        <Link to={`/orgs/${slug}/members`}>Members</Link>
      </p>

      {error !== null && <p role="alert">{error}</p>}
      {saved && <p role="status">Permissions saved.</p>}

      <p>
        <label htmlFor="role-select">Role</label>
        <select
          id="role-select"
          value={selectedRoleId ?? ''}
          onChange={(event) => handleSelectRole(Number(event.target.value))}
        >
          {roles.map((role) => (
            <option key={role.id} value={role.id}>
              {role.name}
              {role.is_system ? ' (system)' : ''}
            </option>
          ))}
        </select>
      </p>

      {selectedRole?.is_system === true && (
        <p role="status">System roles are fixed. Create a custom role to choose your own permissions.</p>
      )}

      <fieldset>
        <legend>Permissions</legend>
        {catalogue.map((permission) => (
          <p key={permission.permission}>
            <input
              id={`permission-${permission.permission}`}
              type="checkbox"
              checked={selected.includes(permission.permission)}
              disabled={locked}
              onChange={() => toggle(permission.permission)}
            />
            <label htmlFor={`permission-${permission.permission}`}>
              {permission.permission} — {permission.label}
            </label>
          </p>
        ))}
      </fieldset>

      <button type="button" disabled={locked || pending} onClick={() => void handleSave()}>
        {pending ? 'Saving…' : 'Save permissions'}
      </button>

      {mayManage && (
        <form onSubmit={handleCreate} noValidate>
          <h2>Create a role</h2>
          <p>
            <label htmlFor="new-role-name">Role name</label>
            <input
              id="new-role-name"
              name="name"
              type="text"
              required
              value={newRoleName}
              onChange={(event) => setNewRoleName(event.target.value)}
            />
          </p>
          <button type="submit" disabled={pending || newRoleName.trim() === ''}>
            Create role
          </button>
        </form>
      )}
    </main>
  )
}
