/**
 * Wire shapes for `/api/v1/billing/` and the org-scoped
 * `/api/v1/orgs/<slug>/billing/` routes.
 *
 * Response shapes are pulled from `schema.d.ts` (Task 17's generated types,
 * mirroring backend/api/v1/billing/serializers.py field-for-field) rather
 * than hand-written, the way api/orgs.ts's `RoleRow`/`MemberRow` predate the
 * generator. `Paginated<T>` itself still isn't generated — DRF's pagination
 * envelope isn't represented in the OpenAPI schema — so it is declared here
 * the same way api/orgs.ts does.
 */

import { api } from './client'
import type { components } from './schema'

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export type Plan = components['schemas']['Plan']
export type Subscription = components['schemas']['Subscription']
export type SubscriptionSnapshot = components['schemas']['SubscriptionSnapshot']
export type Payment = components['schemas']['Payment']
export type Invoice = components['schemas']['Invoice']
export type CheckoutResponse = components['schemas']['CheckoutResponse']
export type VerifyResult = components['schemas']['VerifyResult']

/** The public plan catalogue. Not org-scoped — AllowAny on the backend. */
export const listPlans = (): Promise<Paginated<Plan>> => api.get<Paginated<Plan>>('/api/v1/billing/plans/')

export const getSubscription = (slug: string): Promise<SubscriptionSnapshot> =>
  api.get<SubscriptionSnapshot>(`/api/v1/orgs/${slug}/billing/subscription/`)

/** The client sends only a plan slug; the amount is always server-computed. */
export const checkout = (slug: string, planSlug: string): Promise<CheckoutResponse> =>
  api.post<CheckoutResponse>(`/api/v1/orgs/${slug}/billing/checkout/`, { plan_slug: planSlug })

export const verify = (slug: string, reference: string): Promise<VerifyResult> =>
  api.get<VerifyResult>(`/api/v1/orgs/${slug}/billing/verify/?reference=${encodeURIComponent(reference)}`)

export const changePlan = (slug: string, planSlug: string): Promise<Subscription> =>
  api.post<Subscription>(`/api/v1/orgs/${slug}/billing/change/`, { plan_slug: planSlug })

export const cancel = (slug: string, atPeriodEnd: boolean): Promise<Subscription> =>
  api.post<Subscription>(`/api/v1/orgs/${slug}/billing/cancel/`, { at_period_end: atPeriodEnd })

export const listPayments = (slug: string): Promise<Paginated<Payment>> =>
  api.get<Paginated<Payment>>(`/api/v1/orgs/${slug}/billing/payments/`)

export const listInvoices = (slug: string): Promise<Paginated<Invoice>> =>
  api.get<Paginated<Invoice>>(`/api/v1/orgs/${slug}/billing/invoices/`)
