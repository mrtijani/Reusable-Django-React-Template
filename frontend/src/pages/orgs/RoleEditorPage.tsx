import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useParams } from 'react-router'

import { ApiError } from '../../api/client'
import { createRole, deleteRole, fetchPermissionCatalogue, listRoles, setRolePermissions } from '../../api/orgs'
import type { PermissionDescriptor, RoleRow } from '../../api/orgs'
import { usePermission } from '../../auth/usePermission'
import { Alert, Button, Card, Checkbox, Field, Input, Modal, Select, Skeleton } from '../../design'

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

/**
 * Groups a dotted permission code by the segment after the product prefix
 * ("org"), e.g. "org.members.invite" -> "members". Two-segment codes such as
 * "org.view" have no such segment and fall into a catch-all group.
 */
function namespaceOf(permission: string): string {
  const segments = permission.split('.')
  const namespace = segments.length > 2 ? segments[1] : 'general'
  return namespace.charAt(0).toUpperCase() + namespace.slice(1)
}

function groupByNamespace(catalogue: PermissionDescriptor[]): [string, PermissionDescriptor[]][] {
  const groups = new Map<string, PermissionDescriptor[]>()
  for (const permission of catalogue) {
    const namespace = namespaceOf(permission.permission)
    const existing = groups.get(namespace)
    if (existing === undefined) {
      groups.set(namespace, [permission])
    } else {
      existing.push(permission)
    }
  }
  return [...groups.entries()]
}

export function RoleEditorPage() {
  const { slug = '' } = useParams<{ slug: string }>()
  const mayManage = usePermission('org.roles.manage')

  const [roles, setRoles] = useState<RoleRow[]>([])
  const [catalogue, setCatalogue] = useState<PermissionDescriptor[]>([])
  const [status, setStatus] = useState<'loading' | 'loaded' | 'error'>('loading')
  const [selectedRoleId, setSelectedRoleId] = useState<number | null>(null)
  const [selected, setSelected] = useState<string[]>([])
  const [newRoleName, setNewRoleName] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const [saved, setSaved] = useState(false)
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false)
  const [deletePending, setDeletePending] = useState(false)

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
      setStatus('loaded')
      setError(null)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not load roles.')
      setStatus('error')
    }
  }

  useEffect(() => {
    let cancelled = false
    fetchRoleData(slug).then(
      (data) => {
        if (cancelled) return
        applyRoleData(data)
        setStatus('loaded')
      },
      (caught: unknown) => {
        if (cancelled) return
        setError(caught instanceof ApiError ? caught.message : 'Could not load roles.')
        setStatus('error')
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

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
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

  async function handleDelete() {
    if (selectedRoleId === null) return
    setError(null)
    setDeletePending(true)
    try {
      await deleteRole(slug, selectedRoleId)
      setShowDeleteConfirm(false)
      await refresh()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not delete that role.')
    } finally {
      setDeletePending(false)
    }
  }

  return (
    <>
      <Card
        title={`Roles in ${slug}`}
        actions={
          !locked && (
            <Button variant="danger" onClick={() => setShowDeleteConfirm(true)}>
              Delete this role
            </Button>
          )
        }
      >
        <p>
          <Link to="/orgs">All organizations</Link>
          {' · '}
          <Link to={`/orgs/${slug}/members`}>Members</Link>
        </p>

        {error !== null && (
          <Alert tone="danger" onRetry={() => void refresh()}>
            {error}
          </Alert>
        )}
        {saved && <Alert tone="success">Permissions saved.</Alert>}

        {status === 'loading' && <Skeleton lines={5} />}

        {status === 'loaded' && (
          <>
            <Field id="role-select" label="Role">
              {(props) => (
                <Select
                  {...props}
                  value={selectedRoleId ?? ''}
                  onChange={(event) => handleSelectRole(Number(event.target.value))}
                >
                  {roles.map((role) => (
                    <option key={role.id} value={role.id}>
                      {role.name}
                      {role.is_system ? ' (system)' : ''}
                    </option>
                  ))}
                </Select>
              )}
            </Field>

            {selectedRole?.is_system === true && (
              <Alert tone="info">System roles are fixed. Create a custom role to choose your own permissions.</Alert>
            )}

            <form onSubmit={handleSave}>
              {groupByNamespace(catalogue).map(([namespace, permissions]) => (
                <Card key={namespace} title={namespace}>
                  {permissions.map((permission) => (
                    <Checkbox
                      key={permission.permission}
                      id={`permission-${permission.permission}`}
                      label={`${permission.permission} — ${permission.label}`}
                      checked={selected.includes(permission.permission)}
                      disabled={locked}
                      onChange={() => toggle(permission.permission)}
                    />
                  ))}
                </Card>
              ))}

              <Button type="submit" variant="primary" loading={pending} disabled={locked}>
                Save permissions
              </Button>
            </form>
          </>
        )}

        {mayManage && status === 'loaded' && (
          <form onSubmit={handleCreate} noValidate>
            <h2>Create a role</h2>
            <Field id="new-role-name" label="Role name" required>
              {(props) => (
                <Input
                  {...props}
                  name="name"
                  type="text"
                  value={newRoleName}
                  onChange={(event) => setNewRoleName(event.target.value)}
                />
              )}
            </Field>
            <Button type="submit" variant="secondary" loading={pending} disabled={newRoleName.trim() === ''}>
              Create role
            </Button>
          </form>
        )}
      </Card>

      <Modal
        open={showDeleteConfirm}
        onClose={() => setShowDeleteConfirm(false)}
        title="Delete this role?"
        footer={
          <>
            <Button variant="secondary" onClick={() => setShowDeleteConfirm(false)}>
              Cancel
            </Button>
            <Button variant="danger" loading={deletePending} onClick={() => void handleDelete()}>
              Delete this role
            </Button>
          </>
        }
      >
        <p>This permanently removes the role. Members holding it lose the permissions it grants.</p>
      </Modal>
    </>
  )
}
