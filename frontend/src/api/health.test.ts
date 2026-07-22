import { afterEach, describe, expect, it, vi } from 'vitest'

import { fetchHealth } from './health'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

describe('fetchHealth', () => {
  it('returns the parsed report when the API responds 200', async () => {
    const payload = {
      healthy: true,
      components: { database: true, redis: true, celery: true },
    }
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => payload }),
    )

    await expect(fetchHealth()).resolves.toEqual(payload)
  })

  it('returns the parsed report when the API responds 503, since a degraded system still reports', async () => {
    const payload = {
      healthy: false,
      components: { database: true, redis: false, celery: true },
    }
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({ ok: false, status: 503, json: async () => payload }),
    )

    await expect(fetchHealth()).resolves.toEqual(payload)
  })

  it('throws when the network call fails outright', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('network down')))

    await expect(fetchHealth()).rejects.toThrow('network down')
  })

  it('requests the configured API base URL', async () => {
    const spy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ healthy: true, components: { database: true, redis: true, celery: true } }),
    })
    vi.stubGlobal('fetch', spy)

    await fetchHealth()

    expect(spy).toHaveBeenCalledWith(expect.stringContaining('/api/v1/health/'), expect.anything())
  })
})
