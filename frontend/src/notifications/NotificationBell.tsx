/**
 * The notification bell: an unread badge and a dropdown inbox.
 *
 * Polls the dedicated unread-count endpoint on an interval rather than holding a
 * socket open. That is a deliberate Phase 4 scope decision, not an oversight —
 * real-time transport is left to the product. The interval is configurable so a
 * product can tune it without editing this file.
 *
 * This component renders permission-free data: the backend scopes every response
 * to the authenticated caller, so there is nothing to gate in the UI.
 */

import { useEffect, useState } from 'react'

import {
  listNotifications,
  markAllRead,
  markRead,
  unreadCount,
  type NotificationRow,
} from '../api/notifications'

const POLL_INTERVAL_MS = Number(
  import.meta.env.VITE_NOTIFICATION_POLL_INTERVAL_MS ?? 60000,
)

/**
 * Builds the deep link the design spec promises from a notification's
 * `data` payload. `data` is opaque JSON from the backend (every emitter
 * populates it with whatever is relevant to its event — see
 * `docs/superpowers/specs/2026-07-24-phase-4-communications-design.md`), so
 * this only recognises the shape billing events actually send:
 * `{ subscription_id }` alongside a non-null `organization`. Anything else
 * (an empty `{}`, an account-level notification with no organization) has
 * nothing to link to, and returns null rather than a dangling/empty href.
 *
 * The target is `/orgs/:slug/billing` — the only billing route App.tsx
 * defines (there is no per-subscription route to deep-link into further).
 */
function deepLinkFor(row: NotificationRow): string | null {
  if (row.organization === null) return null

  const data = row.data
  if (typeof data !== 'object' || data === null) return null

  const subscriptionId = (data as Record<string, unknown>).subscription_id
  if (subscriptionId === undefined || subscriptionId === null) return null

  return `/orgs/${row.organization}/billing`
}

export function NotificationBell() {
  const [unread, setUnread] = useState(0)
  const [rows, setRows] = useState<NotificationRow[]>([])
  const [open, setOpen] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Polls the badge count only. The `cancelled` flag follows this repo's
  // existing convention (see HomePage) for dropping a stale response after
  // unmount rather than setting state on a gone component.
  useEffect(() => {
    let cancelled = false

    const pollCount = () => {
      unreadCount()
        .then((result) => {
          if (!cancelled) setUnread(result.unread)
        })
        .catch(() => {
          // A failed poll is not worth surfacing: the next tick retries, and an
          // error toast every 60s during a blip is worse than a stale badge.
        })
    }

    pollCount()
    const timer = setInterval(pollCount, POLL_INTERVAL_MS)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [])

  // Refetches the list whenever the panel transitions to open. The badge is
  // polled continuously, but the list is only ever visible while open, so
  // fetching it on open (rather than adding it to the interval) keeps it fresh
  // for the user without polling requests nobody can see the result of.
  useEffect(() => {
    if (!open) return

    let cancelled = false
    listNotifications()
      .then((page) => {
        if (!cancelled) setRows(page.results)
      })
      .catch(() => {
        // Same rationale as the count poll: keep showing the last-known list
        // rather than surfacing an error for a background refresh.
      })

    return () => {
      cancelled = true
    }
  }, [open])

  // These update local state from the mutation's own response rather than
  // re-polling unreadCount()/listNotifications(): the dedicated count endpoint
  // is polled on its own cadence, and re-fetching immediately after a write
  // would just race that poll for no benefit.
  const onMarkRead = async (id: number) => {
    try {
      const updated = await markRead(id)
      setRows((previous) => previous.map((row) => (row.id === id ? updated : row)))
      setUnread((previous) => Math.max(0, previous - 1))
      setError(null)
    } catch {
      setError('Could not update that notification. Please try again.')
    }
  }

  const onMarkAllRead = async () => {
    try {
      await markAllRead()
      const now = new Date().toISOString()
      setRows((previous) =>
        previous.map((row) => (row.read_at === null ? { ...row, read_at: now } : row)),
      )
      setUnread(0)
      setError(null)
    } catch {
      setError('Could not mark everything read. Please try again.')
    }
  }

  return (
    <div className="notification-bell">
      <button type="button" aria-label="Notifications" onClick={() => setOpen(!open)}>
        Notifications
        {unread > 0 && <span data-testid="unread-badge">{unread}</span>}
      </button>

      {open && (
        <div role="menu" className="notification-bell__panel">
          <div className="notification-bell__header">
            <strong>Notifications</strong>
            {unread > 0 && (
              <button type="button" onClick={() => void onMarkAllRead()}>
                Mark all read
              </button>
            )}
          </div>

          {error && <p role="alert">{error}</p>}

          {rows.length === 0 ? (
            <p>Nothing yet.</p>
          ) : (
            <ul>
              {rows.map((row) => {
                const link = deepLinkFor(row)
                return (
                  <li key={row.id} data-unread={row.read_at === null ? 'true' : 'false'}>
                    <p>{row.title}</p>
                    <p>{row.body}</p>
                    {link !== null && (
                      <p>
                        <a href={link}>View details</a>
                      </p>
                    )}
                    {row.read_at === null && (
                      <button type="button" onClick={() => void onMarkRead(row.id)}>
                        Mark read
                      </button>
                    )}
                  </li>
                )
              })}
            </ul>
          )}

          <p className="notification-bell__footer">
            <a href="/settings/notifications">Notification preferences</a>
          </p>
        </div>
      )}
    </div>
  )
}
