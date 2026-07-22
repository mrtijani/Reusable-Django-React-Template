import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from './App'
import * as healthApi from './api/health'

afterEach(() => {
  vi.restoreAllMocks()
})

describe('App', () => {
  it('renders each component status once the report loads', async () => {
    vi.spyOn(healthApi, 'fetchHealth').mockResolvedValue({
      healthy: true,
      components: { database: true, redis: true, celery: true },
    })

    render(<App />)

    await waitFor(() => {
      expect(screen.getByTestId('component-database')).toHaveTextContent('up')
    })
    expect(screen.getByTestId('component-redis')).toHaveTextContent('up')
    expect(screen.getByTestId('component-celery')).toHaveTextContent('up')
    expect(screen.getByTestId('overall-status')).toHaveTextContent('Healthy')
  })

  it('shows which component is down when the system is degraded', async () => {
    vi.spyOn(healthApi, 'fetchHealth').mockResolvedValue({
      healthy: false,
      components: { database: true, redis: false, celery: true },
    })

    render(<App />)

    await waitFor(() => {
      expect(screen.getByTestId('component-redis')).toHaveTextContent('down')
    })
    expect(screen.getByTestId('overall-status')).toHaveTextContent('Degraded')
  })

  it('shows an error state when the backend is unreachable', async () => {
    vi.spyOn(healthApi, 'fetchHealth').mockRejectedValue(new Error('network down'))

    render(<App />)

    await waitFor(() => {
      expect(screen.getByTestId('overall-status')).toHaveTextContent('Unreachable')
    })
  })
})
