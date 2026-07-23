import { useAuth } from './AuthProvider'

/**
 * Whether the current user holds a permission in the active organization.
 *
 * ---------------------------------------------------------------------------
 * THIS IS A UX AFFORDANCE, NOT A SECURITY CONTROL.
 *
 * The list this reads is a copy of what the backend resolved for the active
 * organization at the last /api/v1/auth/me/ call. The backend INDEPENDENTLY
 * re-derives permissions on EVERY request through `HasOrgPermission` (Task 14)
 * and will return 403 — or 404 for an organization you do not belong to —
 * regardless of what this hook returned.
 *
 * Use it to hide buttons the user cannot use. Never use it as the reason an
 * action is safe. If you find yourself relying on this hook to keep someone
 * out of something, the check belongs in a domain service and a DRF permission
 * class instead. This is the line a generated product is most likely to cross.
 * ---------------------------------------------------------------------------
 */
export function usePermission(permission: string): boolean {
  const { permissions } = useAuth()
  return permissions.includes(permission)
}
