import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError, api, apiRequest, resetAuthState } from './client'

function jsonResponse(status: number, body: unknown): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response
}

function clearCookies(): void {
  for (const entry of document.cookie.split('; ')) {
    const name = entry.split('=')[0]
    if (name) document.cookie = `${name}=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/`
  }
}

beforeEach(() => {
  resetAuthState()
  clearCookies()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('apiRequest', () => {
  it('attaches X-CSRFToken from the readable cookie on an unsafe method', async () => {
    document.cookie = 'csrftoken=csrf-abc'
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { ok: true }))
    vi.stubGlobal('fetch', fetchMock)

    await api.post('/api/v1/auth/login/', { email: 'a@example.com', password: 'pw-12345' })

    const init = fetchMock.mock.calls[0][1] as RequestInit
    const headers = init.headers as Record<string, string>
    expect(headers['X-CSRFToken']).toBe('csrf-abc')
    expect(init.credentials).toBe('include')
  })

  it('does not attach X-CSRFToken on a safe method', async () => {
    document.cookie = 'csrftoken=csrf-abc'
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { ok: true }))
    vi.stubGlobal('fetch', fetchMock)

    await api.get('/api/v1/auth/me/')

    const init = fetchMock.mock.calls[0][1] as RequestInit
    const headers = init.headers as Record<string, string>
    expect(headers['X-CSRFToken']).toBeUndefined()
    expect(init.credentials).toBe('include')
  })

  it('refreshes once and replays the original request after a 401', async () => {
    // A csrftoken cookie already exists here, as it would for any session that
    // has made it far enough to see a 401 — refresh is itself an unsafe (POST)
    // request and would otherwise trigger its own CSRF bootstrap fetch first.
    document.cookie = 'csrftoken=csrf-abc'
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(401, { error: { code: 'not_authenticated', message: 'no' } }))
      .mockResolvedValueOnce(jsonResponse(200, {}))
      .mockResolvedValueOnce(jsonResponse(200, { email: 'a@example.com' }))
    vi.stubGlobal('fetch', fetchMock)

    await expect(api.get('/api/v1/auth/me/')).resolves.toEqual({ email: 'a@example.com' })

    expect(fetchMock).toHaveBeenCalledTimes(3)
    expect(fetchMock.mock.calls[1][0]).toContain('/api/v1/auth/refresh/')
    expect(fetchMock.mock.calls[2][0]).toContain('/api/v1/auth/me/')
  })

  it('shares one refresh across concurrent 401s instead of stampeding', async () => {
    // Rotation blacklists the presented token, so a second parallel refresh
    // would fail against a token the first refresh already invalidated.
    const fetchMock = vi.fn((input: string) => {
      if (input.includes('/api/v1/auth/refresh/')) {
        return Promise.resolve(jsonResponse(200, {}))
      }
      const call = fetchMock.mock.calls.filter(([url]) => !String(url).includes('refresh')).length
      // The first three product calls 401; the replays succeed.
      return Promise.resolve(call <= 3 ? jsonResponse(401, { error: { code: 'x', message: 'x' } }) : jsonResponse(200, { n: call }))
    })
    vi.stubGlobal('fetch', fetchMock)

    await Promise.all([
      api.get('/api/v1/orgs/'),
      api.get('/api/v1/orgs/'),
      api.get('/api/v1/orgs/'),
    ])

    const refreshCalls = fetchMock.mock.calls.filter(([url]) => String(url).includes('/api/v1/auth/refresh/'))
    expect(refreshCalls).toHaveLength(1)
  })

  it('does not loop when the refresh itself fails', async () => {
    // See the CSRF-cookie note above: refresh is a POST, so it needs a
    // pre-existing csrftoken cookie to avoid an extra bootstrap fetch here.
    document.cookie = 'csrftoken=csrf-abc'
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(401, { error: { code: 'not_authenticated', message: 'no' } }))
    vi.stubGlobal('fetch', fetchMock)

    await expect(api.get('/api/v1/auth/me/')).rejects.toBeInstanceOf(ApiError)

    // Original request + exactly one refresh attempt. No replay, no second refresh.
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('stops attempting a refresh once the session has ended', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(401, { error: { code: 'not_authenticated', message: 'no' } }))
    vi.stubGlobal('fetch', fetchMock)

    await expect(api.get('/api/v1/auth/me/')).rejects.toBeInstanceOf(ApiError)
    fetchMock.mockClear()

    await expect(api.get('/api/v1/orgs/')).rejects.toBeInstanceOf(ApiError)

    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('surfaces the error envelope as an ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse(403, { error: { code: 'permission_denied', message: 'Not allowed.', details: { permission: 'org.members.invite' } } }),
      ),
    )

    await expect(apiRequest('/api/v1/orgs/acme/members/invite/', { method: 'POST' })).rejects.toMatchObject({
      status: 403,
      code: 'permission_denied',
      message: 'Not allowed.',
    })
  })

  it('bootstraps the csrftoken cookie before the first unsafe request when absent', async () => {
    const fetchMock = vi.fn((input: string, init?: RequestInit) => {
      void init
      if (input.includes('/api/v1/auth/csrf/')) {
        document.cookie = 'csrftoken=csrf-bootstrapped'
        return Promise.resolve(jsonResponse(200, {}))
      }
      return Promise.resolve(jsonResponse(200, { ok: true }))
    })
    vi.stubGlobal('fetch', fetchMock)

    await api.post('/api/v1/auth/login/', { email: 'a@example.com', password: 'pw-12345' })

    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(fetchMock.mock.calls[0][0]).toContain('/api/v1/auth/csrf/')
    const postInit = fetchMock.mock.calls[1][1] as RequestInit
    const headers = postInit.headers as Record<string, string>
    expect(headers['X-CSRFToken']).toBe('csrf-bootstrapped')
  })

  it('does not crash parsing a plain non-envelope 403 body', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 403,
        json: async () => {
          throw new SyntaxError('Unexpected token < in JSON')
        },
      } as unknown as Response),
    )

    await expect(apiRequest('/api/v1/orgs/acme/members/invite/', { method: 'POST' })).rejects.toMatchObject({
      status: 403,
    })
  })
})
