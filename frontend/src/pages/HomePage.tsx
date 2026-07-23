import { useEffect, useState } from 'react'
import { Link } from 'react-router'

import { fetchHealth, type HealthReport } from '../api/health'
import { useAuth } from '../auth/AuthProvider'

type Status = 'loading' | 'loaded' | 'error'

export function HomePage() {
  const { user, logout } = useAuth()
  const [report, setReport] = useState<HealthReport | null>(null)
  const [status, setStatus] = useState<Status>('loading')

  useEffect(() => {
    let cancelled = false
    fetchHealth()
      .then((result) => {
        if (cancelled) return
        setReport(result)
        setStatus('loaded')
      })
      .catch(() => {
        if (cancelled) return
        setStatus('error')
      })
    return () => {
      cancelled = true
    }
  }, [])

  const overall =
    status === 'error' ? 'Unreachable' : report?.healthy ? 'Healthy' : status === 'loading' ? 'Checking…' : 'Degraded'

  return (
    <main>
      <h1>System status</h1>
      <p data-testid="signed-in-as">Signed in as {user?.email ?? 'nobody'}</p>
      <p data-testid="overall-status">{overall}</p>
      <p>
        <Link to="/orgs">Organizations</Link>
      </p>
      {report && (
        <ul>
          {(Object.keys(report.components) as Array<keyof HealthReport['components']>).map((name) => (
            <li key={name} data-testid={`component-${name}`}>
              {name}: {report.components[name] ? 'up' : 'down'}
            </li>
          ))}
        </ul>
      )}
      <button type="button" onClick={() => void logout()}>
        Sign out
      </button>
    </main>
  )
}
