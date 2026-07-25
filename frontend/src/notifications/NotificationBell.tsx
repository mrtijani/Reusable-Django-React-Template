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
 *
 * The panel is a Card in a positioned container rather than DropdownMenu: its rows
 * need a title, a body, an optional deep link, and a per-row "Mark read" action —
 * richer than DropdownMenu's MenuItem (a single label + onSelect) supports. It
 * reproduces DropdownMenu's own Escape-closes / click-outside-closes / focus-returns
 * behaviour by hand so the interaction contract stays identical.
 */

import { useCallback, useEffect, useRef, useState } from 'react'

import {
  listNotifications,
  markAllRead,
  markRead,
  unreadCount,
  type NotificationRow,
} from '../api/notifications'
import { Alert, Badge, Button, Card, EmptyState } from '../design'
import styles from './NotificationBell.module.css'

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

  const triggerRef = useRef<HTMLButtonElement>(null)
  const wrapperRef = useRef<HTMLDivElement>(null)

  const close = useCallback((returnFocus: boolean) => {
    setOpen(false)
    if (returnFocus) triggerRef.current?.focus()
  }, [])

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

  // Escape closes and returns focus to the trigger — the same contract
  // DropdownMenu's own keydown handler provides.
  useEffect(() => {
    if (!open) return
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') close(true)
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [open, close])

  // A click outside the wrapper closes without stealing focus back — mirrors
  // DropdownMenu's document mousedown listener.
  useEffect(() => {
    if (!open) return
    function onDocumentMouseDown(event: MouseEvent) {
      if (wrapperRef.current?.contains(event.target as Node) !== true) close(false)
    }
    document.addEventListener('mousedown', onDocumentMouseDown)
    return () => document.removeEventListener('mousedown', onDocumentMouseDown)
  }, [open, close])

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
    <div className={styles.wrapper} ref={wrapperRef}>
      <Button
        ref={triggerRef}
        variant="ghost"
        aria-label="Notifications"
        aria-haspopup="true"
        aria-expanded={open}
        onClick={() => setOpen((current) => !current)}
      >
        Notifications
        {unread > 0 && (
          <span data-testid="unread-badge">
            <Badge tone="danger">{unread}</Badge>
          </span>
        )}
      </Button>

      {open && (
        <div className={styles.panel}>
          <Card
            title="Notifications"
            actions={
              unread > 0 && (
                <Button variant="ghost" size="sm" onClick={() => void onMarkAllRead()}>
                  Mark all read
                </Button>
              )
            }
          >
            {error !== null && <Alert tone="danger">{error}</Alert>}

            {rows.length === 0 ? (
              <EmptyState title="You're all caught up" />
            ) : (
              <ul className={styles.list}>
                {rows.map((row) => {
                  const link = deepLinkFor(row)
                  return (
                    <li key={row.id} className={styles.row} data-unread={row.read_at === null ? 'true' : 'false'}>
                      <p className={styles.title}>{row.title}</p>
                      <p>{row.body}</p>
                      {link !== null && (
                        <p>
                          <a href={link}>View details</a>
                        </p>
                      )}
                      {row.read_at === null && (
                        <Button variant="secondary" size="sm" onClick={() => void onMarkRead(row.id)}>
                          Mark read
                        </Button>
                      )}
                    </li>
                  )
                })}
              </ul>
            )}

            <p className={styles.footer}>
              <a href="/notifications/preferences">Notification preferences</a>
            </p>
          </Card>
        </div>
      )}
    </div>
  )
}
