/**
 * The category x channel notification preference grid.
 *
 * The backend returns the FULL grid with defaults already merged over any stored
 * overrides, so this component never needs to know what the defaults are — it
 * renders exactly what it is given. A toggle sends only the changed cell and
 * re-renders from the authoritative grid that comes back.
 *
 * Each cell autosaves on toggle rather than waiting for a page-level "Save"
 * action: there is no batch of unsaved edits to lose, so a per-cell save keeps
 * the grid always consistent with what the backend has stored.
 */

import { useEffect, useState } from 'react'

import { getPreferences, putPreferences, type PreferenceRow } from '../../api/notifications'
import { Alert, Card, Checkbox, Skeleton, Table, useToast } from '../../design'
import type { Column } from '../../design'

const CHANNEL_LABELS: Record<string, string> = {
  in_app: 'in-app',
  email: 'email',
}

type Status = 'loading' | 'loaded' | 'error'

export function PreferencesPage() {
  const { show } = useToast()
  const [rows, setRows] = useState<PreferenceRow[]>([])
  const [status, setStatus] = useState<Status>('loading')
  const [loadError, setLoadError] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  function load() {
    setStatus('loading')
    getPreferences()
      .then((result) => {
        setRows(result)
        setStatus('loaded')
      })
      .catch(() => {
        setLoadError('Could not load your notification preferences.')
        setStatus('error')
      })
  }

  // The `cancelled` flag follows this repo's existing convention (see
  // NotificationBell) for dropping a stale response after unmount rather than
  // setting state on a gone component, and avoids setState-in-effect lint
  // issues an async IIFE would trip.
  useEffect(() => {
    let cancelled = false

    getPreferences()
      .then((result) => {
        if (!cancelled) {
          setRows(result)
          setStatus('loaded')
        }
      })
      .catch(() => {
        if (!cancelled) {
          setLoadError('Could not load your notification preferences.')
          setStatus('error')
        }
      })

    return () => {
      cancelled = true
    }
  }, [])

  const toggle = async (category: string, channel: string, enabled: boolean) => {
    setSaving(true)
    setActionError(null)
    try {
      // Only the changed cell is sent; the response is the whole merged grid.
      setRows(await putPreferences([{ category, channel, enabled }]))
      show({ message: 'Notification preferences saved.', tone: 'success' })
    } catch {
      setActionError('Could not save that change.')
    } finally {
      setSaving(false)
    }
  }

  const columns: Column<PreferenceRow>[] = [
    { key: 'category', header: 'Category', cell: (row) => row.label },
    ...Object.keys(CHANNEL_LABELS).map(
      (channel): Column<PreferenceRow> => ({
        key: channel,
        header: CHANNEL_LABELS[channel],
        align: 'end',
        cell: (row) => {
          const checked = row.channels[channel] === true
          const label = `${row.label} — ${CHANNEL_LABELS[channel]}`
          return (
            <Checkbox
              id={`pref-${row.category}-${channel}`}
              label={<span className="sr-only">{label}</span>}
              checked={checked}
              disabled={saving}
              onChange={() => void toggle(row.category, channel, !checked)}
            />
          )
        },
      }),
    ),
  ]

  return (
    <Card title="Notification preferences">
      <p>
        Choose how you hear about each kind of update. Security emails such as address verification, password
        resets, and organization invitations are always sent.
      </p>

      {status === 'error' && (
        <Alert tone="danger" onRetry={load}>
          {loadError}
        </Alert>
      )}

      {status === 'loading' && <Skeleton lines={4} />}

      {status === 'loaded' && (
        <>
          {actionError !== null && <Alert tone="danger">{actionError}</Alert>}
          <Table caption="Notification preferences" rows={rows} rowKey={(row) => row.category} columns={columns} />
        </>
      )}
    </Card>
  )
}
