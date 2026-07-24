/**
 * Wire shapes for `/api/v1/notifications/`.
 *
 * Response shapes come from `schema.d.ts` (generated from the backend's OpenAPI
 * schema) rather than hand-written, for the reason api/billing.ts records:
 * hand-written contracts drifted from the serializers throughout Phase 2.
 * `Paginated<T>` is still declared locally — DRF's pagination envelope is not
 * represented in the schema.
 */

import { api } from './client'
import type { components } from './schema'
import type { Paginated } from './billing'

export type NotificationRow = components['schemas']['Notification']
export type PreferenceRow = components['schemas']['PreferenceRow']

export type UnreadCount = components['schemas']['UnreadCount']
export type ReadAllResult = components['schemas']['ReadAllResult']
export type PreferenceUpdate = components['schemas']['PreferenceUpdateRequest']

/** The caller's inbox. `unreadOnly` maps to the backend's `?unread=true`. */
export const listNotifications = (unreadOnly = false): Promise<Paginated<NotificationRow>> =>
  api.get<Paginated<NotificationRow>>(
    `/api/v1/notifications/${unreadOnly ? '?unread=true' : ''}`,
  )

/** What the bell badge polls. Deliberately its own endpoint — it does not
 *  re-fetch the whole list just to count. */
export const unreadCount = (): Promise<UnreadCount> =>
  api.get<UnreadCount>('/api/v1/notifications/unread-count/')

export const markRead = (id: number): Promise<NotificationRow> =>
  api.post<NotificationRow>(`/api/v1/notifications/${id}/read/`)

export const markAllRead = (): Promise<ReadAllResult> =>
  api.post<ReadAllResult>('/api/v1/notifications/read-all/')

export const getPreferences = (): Promise<PreferenceRow[]> =>
  api.get<PreferenceRow[]>('/api/v1/notifications/preferences/')

export const putPreferences = (
  preferences: PreferenceUpdate[],
): Promise<PreferenceRow[]> =>
  api.put<PreferenceRow[]>('/api/v1/notifications/preferences/', { preferences })
