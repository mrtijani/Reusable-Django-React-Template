import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router'

import { fetchHealth, type HealthReport } from '../api/health'
import { useAuth } from '../auth/AuthProvider'
import { Alert, Badge, Card, Skeleton, Table } from '../design'

type Status = 'loading' | 'loaded' | 'error'

export function HomePage() {
  const { user } = useAuth()
  const [report, setReport] = useState<HealthReport | null>(null)
  const [status, setStatus] = useState<Status>('loading')

  // The user-initiated retry. It does not need the mount effect's cancellation
  // guard: a retry that resolves after unmount only sets state on a dead
  // component if the user navigated away mid-retry, which React already
  // tolerates for a manually-triggered fetch outside an effect.
  const load = useCallback(() => {
    setStatus('loading')
    fetchHealth()
      .then((result) => {
        setReport(result)
        setStatus('loaded')
      })
      .catch(() => setStatus('error'))
  }, [])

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

  const badgeTone = status === 'error' ? 'danger' : report?.healthy === true ? 'success' : 'warning'

  return (
    <>
      <h1>System status</h1>
      <p data-testid="signed-in-as">Signed in as {user?.email ?? 'nobody'}</p>
      {/* AppShell (Task 18) will own primary navigation once it is wired into
          App.tsx's routes; until then this is the only way to reach /orgs, and
          identity.spec.ts's e2e flow depends on it, so it stays here rather
          than being dropped alongside <main> and the sign-out button. */}
      <p>
        <Link to="/orgs">Organizations</Link>
      </p>

      <Card title="Overall" actions={<Badge tone={badgeTone}>{overall}</Badge>}>
        <span data-testid="overall-status" className="sr-only">
          {overall}
        </span>

        {status === 'loading' && <Skeleton lines={3} />}

        {status === 'error' && (
          <Alert tone="danger" onRetry={load}>
            Could not reach the health endpoint.
          </Alert>
        )}

        {status === 'loaded' && report !== null && (
          <Table
            caption="Component health"
            rows={(Object.keys(report.components) as Array<keyof HealthReport['components']>).map(
              (name) => ({ name, up: report.components[name] }),
            )}
            rowKey={(row) => row.name}
            columns={[
              { key: 'name', header: 'Component', cell: (row) => row.name },
              {
                key: 'state',
                header: 'State',
                align: 'end',
                cell: (row) => (
                  <span data-testid={`component-${row.name}`}>
                    <Badge tone={row.up ? 'success' : 'danger'}>{row.up ? 'up' : 'down'}</Badge>
                  </span>
                ),
              },
            ]}
          />
        )}
      </Card>
    </>
  )
}
