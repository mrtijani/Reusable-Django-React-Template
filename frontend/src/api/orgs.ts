/**
 * Wire shapes for `/api/v1/orgs/`.
 *
 * Field names mirror backend/api/v1/orgs/serializers.py and views.py
 * field-for-field — those are the source of truth. Notably:
 *  - Members are keyed by `user_id` (there is no separate membership id in the
 *    payload), and the member-scoped endpoints take that same id in the URL.
 *  - Assigning a role and editing a role's permissions are both HTTP PUT on
 *    the backend (MemberRoleView.put / RoleDetailView.put) — there is no PATCH
 *    handler, so sending PATCH would 405. This is a deliberate correction to
 *    an earlier draft of this task that assumed PATCH.
 *  - The permission catalogue entries are `{permission, label}`, not
 *    `{code, description}`.
 */

import { api } from './client'

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface RoleRow {
  id: number
  name: string
  is_system: boolean
  description: string
  permissions: string[]
}

export interface MemberRow {
  user_id: number
  email: string
  status: 'invited' | 'active'
  joined_at: string | null
  role: RoleRow
}

export interface PermissionDescriptor {
  permission: string
  label: string
}

export const listMembers = (slug: string): Promise<Paginated<MemberRow>> =>
  api.get<Paginated<MemberRow>>(`/api/v1/orgs/${slug}/members/`)

export const inviteMember = (slug: string, email: string, roleId: number): Promise<unknown> =>
  api.post(`/api/v1/orgs/${slug}/members/invite/`, { email, role_id: roleId })

export const removeMember = (slug: string, userId: number): Promise<unknown> =>
  api.del(`/api/v1/orgs/${slug}/members/${userId}/`)

export const assignRole = (slug: string, userId: number, roleId: number): Promise<unknown> =>
  api.put(`/api/v1/orgs/${slug}/members/${userId}/role/`, { role_id: roleId })

export const listRoles = (slug: string): Promise<Paginated<RoleRow>> =>
  api.get<Paginated<RoleRow>>(`/api/v1/orgs/${slug}/roles/`)

export const createRole = (
  slug: string,
  name: string,
  permissions: string[] = [],
  description = '',
): Promise<RoleRow> => api.post<RoleRow>(`/api/v1/orgs/${slug}/roles/`, { name, description, permissions })

export const setRolePermissions = (slug: string, roleId: number, permissions: string[]): Promise<unknown> =>
  api.put(`/api/v1/orgs/${slug}/roles/${roleId}/`, { permissions })

export const deleteRole = (slug: string, roleId: number): Promise<unknown> =>
  api.del(`/api/v1/orgs/${slug}/roles/${roleId}/`)

/**
 * The permission catalogue is a fixed, code-declared vocabulary rather than a
 * queryset, so it is not paginated. It is wrapped in a `permissions` key
 * rather than returned as a bare array, which leaves room to add catalogue
 * metadata later without breaking this caller.
 */
export const fetchPermissionCatalogue = async (): Promise<PermissionDescriptor[]> => {
  const body = await api.get<{ permissions: PermissionDescriptor[] }>('/api/v1/orgs/permissions/')
  return body.permissions
}
