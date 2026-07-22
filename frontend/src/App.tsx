import { useEffect, useState } from 'react'

import { fetchHealth, type HealthReport } from './api/health'

type Status = 'loading' | 'loaded' | 'error'

export default function App() {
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
      <p data-testid="overall-status">{overall}</p>
      {report && (
        <ul>
          {(Object.keys(report.components) as Array<keyof HealthReport['components']>).map((name) => (
            <li key={name} data-testid={`component-${name}`}>
              {name}: {report.components[name] ? 'up' : 'down'}
            </li>
          ))}
        </ul>
      )}
    </main>
  )
}
