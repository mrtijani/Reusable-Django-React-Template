/**
 * The shape returned by GET /api/v1/auth/me/ (Task 8).
 *
 * Field names and nesting mirror
 * backend/api/v1/auth/serializers.py::user_payload field-for-field — that
 * function is the source of truth. If the backend payload changes, update
 * this file to match it, not the other way around.
 */

export interface OrganizationSummary {
  slug: string
  name: string
}

export interface Membership {
  slug: string
  name: string
  /** The role name as a plain string. The backend only lists ACTIVE
   * memberships, so there is no separate status field to carry here. */
  role: string
}

export interface CurrentUser {
  id: number
  email: string
  first_name: string
  last_name: string
  is_verified: boolean
  date_joined: string
}

export interface MeResponse {
  id: number
  email: string
  first_name: string
  last_name: string
  is_verified: boolean
  date_joined: string
  memberships: Membership[]
  active_organization: OrganizationSummary | null
  permissions: string[]
}

/** The payload RegisterPage collects. AuthProvider.register translates this to
 * the API's snake_case field names. */
export interface RegisterInput {
  email: string
  password: string
  firstName: string
  lastName: string
  organizationName: string
}
