/**
 * The category x channel notification preference grid.
 *
 * The backend returns the FULL grid with defaults already merged over any stored
 * overrides, so this component never needs to know what the defaults are — it
 * renders exactly what it is given. A toggle sends only the changed cell and
 * re-renders from the authoritative grid that comes back.
 */

import { useEffect, useState } from 'react'

import { getPreferences, putPreferences, type PreferenceRow } from '../../api/notifications'

const CHANNEL_LABELS: Record<string, string> = {
  in_app: 'in-app',
  email: 'email',
}

export function PreferencesPage() {
  const [rows, setRows] = useState<PreferenceRow[]>([])
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  // The `cancelled` flag follows this repo's existing convention (see
  // NotificationBell) for dropping a stale response after unmount rather than
  // setting state on a gone component, and avoids setState-in-effect lint
  // issues an async IIFE would trip.
  useEffect(() => {
    let cancelled = false

    getPreferences()
      .then((result) => {
        if (!cancelled) setRows(result)
      })
      .catch(() => {
        if (!cancelled) setError('Could not load your notification preferences.')
      })

    return () => {
      cancelled = true
    }
  }, [])

  const toggle = async (category: string, channel: string, enabled: boolean) => {
    setSaving(true)
    setError(null)
    try {
      // Only the changed cell is sent; the response is the whole merged grid.
      setRows(await putPreferences([{ category, channel, enabled }]))
    } catch {
      setError('Could not save that change.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <section>
      <h1>Notification preferences</h1>
      <p>
        Choose how you hear about each kind of update. Security emails such as
        address verification, password resets, and organization invitations are always sent.
      </p>

      {error !== null && <p role="alert">{error}</p>}

      <table>
        <thead>
          <tr>
            <th scope="col">Category</th>
            {Object.keys(CHANNEL_LABELS).map((channel) => (
              <th scope="col" key={channel}>
                {CHANNEL_LABELS[channel]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.category}>
              <th scope="row">{row.label}</th>
              {Object.keys(CHANNEL_LABELS).map((channel) => {
                const checked = row.channels[channel] === true
                const label = `${row.label} — ${CHANNEL_LABELS[channel]}`
                return (
                  <td key={channel}>
                    <input
                      type="checkbox"
                      aria-label={label}
                      checked={checked}
                      disabled={saving}
                      onChange={() => void toggle(row.category, channel, !checked)}
                    />
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}
