export interface HealthComponents {
  database: boolean
  redis: boolean
  celery: boolean
}

export interface HealthReport {
  healthy: boolean
  components: HealthComponents
}

// Resolved by the BROWSER, so it must be a host-published URL, never a Compose
// service name. See .env.example for why this differs from INTERNAL_API_BASE_URL.
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

/**
 * Fetch the system health report.
 *
 * A 503 is a valid, meaningful response here — the system is reachable and
 * telling us it is degraded — so only a transport failure rejects.
 */
export async function fetchHealth(): Promise<HealthReport> {
  const response = await fetch(`${API_BASE_URL}/api/v1/health/`, {
    headers: { Accept: 'application/json' },
  })
  return (await response.json()) as HealthReport
}
