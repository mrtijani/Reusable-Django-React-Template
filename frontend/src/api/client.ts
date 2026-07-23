// Resolved by the BROWSER, so it must be a host-published URL, never a Compose
// service name. See .env.example and src/api/health.ts.
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

const REFRESH_PATH = '/api/v1/auth/refresh/'
const CSRF_PATH = '/api/v1/auth/csrf/'
const UNSAFE_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])

export interface RequestOptions {
  method?: string
  body?: unknown
  signal?: AbortSignal
}

interface ErrorEnvelope {
  error?: { code?: string; message?: string; details?: unknown }
}

/** Every non-2xx response from the API arrives as one of these. */
export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: unknown

  constructor(status: number, code: string, message: string, details: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

// --- session state ----------------------------------------------------------
//
// A refresh that fails ends the session. The latch below stops every subsequent
// request from re-attempting it, which is what would otherwise turn one expired
// session into an unbounded stream of refresh calls.
let refreshInFlight: Promise<boolean> | null = null
let csrfInFlight: Promise<void> | null = null
let sessionEnded = false

const authLostListeners = new Set<() => void>()

/** Subscribe to "the refresh failed, you are logged out". Returns an unsubscribe. */
export function onAuthLost(listener: () => void): () => void {
  authLostListeners.add(listener)
  return () => {
    authLostListeners.delete(listener)
  }
}

/**
 * Clear the session-ended latch.
 *
 * Called by AuthProvider before a login attempt (an anonymous boot request
 * legitimately 401s and sets the latch) and by tests between cases.
 */
export function resetAuthState(): void {
  sessionEnded = false
  refreshInFlight = null
}

function notifyAuthLost(): void {
  for (const listener of authLostListeners) listener()
}

// --- request plumbing -------------------------------------------------------

function readCookie(name: string): string | null {
  const prefix = `${name}=`
  const entry = document.cookie.split('; ').find((candidate) => candidate.startsWith(prefix))
  return entry === undefined ? null : decodeURIComponent(entry.slice(prefix.length))
}

/**
 * Ensure the readable csrftoken cookie exists before an unsafe request.
 *
 * Django only sets that cookie when a view actually requests the token, so on a
 * cold browser it is absent and the very first POST — login or register — would
 * be sent with no X-CSRFToken and rejected 403. Task 8's GET /api/v1/auth/csrf/
 * exists solely to mint it. Safe methods skip this; the cookie is already there
 * for every request after the first.
 */
async function ensureCsrfCookie(): Promise<string | null> {
  const existing = readCookie('csrftoken')
  if (existing !== null) return existing

  // Coalesce concurrent bootstraps into ONE GET /csrf/, for the same reason
  // refreshSession coalesces refreshes. Django mints a FRESH CSRF secret on
  // every /csrf/ call made without an existing cookie, so two parallel
  // bootstraps set two different csrftoken cookies from two different secrets;
  // whichever response lands last wins the cookie jar, and a request that had
  // already read the other token is then rejected with "CSRF token from the
  // 'X-Csrftoken' HTTP header incorrect". Sharing one in-flight bootstrap means
  // N concurrent unsafe requests on a cold browser all see one secret.
  if (csrfInFlight === null) {
    const attempt = fetch(`${API_BASE_URL}${CSRF_PATH}`, { method: 'GET', credentials: 'include' }).then(
      () => undefined,
      () => undefined,
    )
    csrfInFlight = attempt
    void attempt.finally(() => {
      csrfInFlight = null
    })
  }
  await csrfInFlight
  return readCookie('csrftoken')
}

async function send(path: string, options: RequestOptions): Promise<Response> {
  const method = (options.method ?? 'GET').toUpperCase()
  const headers: Record<string, string> = { Accept: 'application/json' }

  if (options.body !== undefined) headers['Content-Type'] = 'application/json'

  // The session cookies are httpOnly, so JS cannot attach an Authorization
  // header — which is exactly why CSRF protection is mandatory. Django's
  // csrftoken cookie is deliberately readable; this is the double-submit half.
  if (UNSAFE_METHODS.has(method)) {
    const csrfToken = await ensureCsrfCookie()
    if (csrfToken !== null) headers['X-CSRFToken'] = csrfToken
  }

  return fetch(`${API_BASE_URL}${path}`, {
    method,
    headers,
    credentials: 'include',
    signal: options.signal,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  })
}

/**
 * Refresh the session, sharing one in-flight attempt across all callers.
 *
 * Task 7 enables ROTATE_REFRESH_TOKENS and BLACKLIST_AFTER_ROTATION. If N
 * concurrent 401s each fired their own refresh, the first rotation would
 * blacklist the token the other N-1 are presenting and log the user out. The
 * shared promise is the correctness fix, not a performance tweak.
 */
function refreshSession(): Promise<boolean> {
  if (refreshInFlight === null) {
    const attempt = send(REFRESH_PATH, { method: 'POST' })
      .then((response) => response.ok)
      .catch(() => false)
    refreshInFlight = attempt
    // Released only once settled, so any 401 arriving mid-flight joins THIS
    // attempt rather than starting a second one.
    void attempt.finally(() => {
      refreshInFlight = null
    })
  }
  return refreshInFlight
}

async function toApiError(response: Response): Promise<ApiError> {
  let envelope: ErrorEnvelope = {}
  try {
    envelope = (await response.json()) as ErrorEnvelope
  } catch {
    envelope = {}
  }
  return new ApiError(
    response.status,
    envelope.error?.code ?? 'error',
    envelope.error?.message ?? `Request failed with status ${response.status}.`,
    envelope.error?.details,
  )
}

/**
 * Call the API with credentials, CSRF, and a single refresh-and-replay on 401.
 *
 * The replay happens at most once per request. A failed refresh ends the
 * session rather than being retried, so an expired session cannot become an
 * infinite loop.
 */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  let response = await send(path, options)

  if (response.status === 401 && path !== REFRESH_PATH && !sessionEnded) {
    const refreshed = await refreshSession()
    if (!refreshed) {
      sessionEnded = true
      notifyAuthLost()
      throw await toApiError(response)
    }
    response = await send(path, options)
  }

  if (!response.ok) throw await toApiError(response)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export const api = {
  get: <T>(path: string, signal?: AbortSignal): Promise<T> => apiRequest<T>(path, { signal }),
  post: <T>(path: string, body?: unknown): Promise<T> => apiRequest<T>(path, { method: 'POST', body }),
  patch: <T>(path: string, body: unknown): Promise<T> => apiRequest<T>(path, { method: 'PATCH', body }),
  put: <T>(path: string, body: unknown): Promise<T> => apiRequest<T>(path, { method: 'PUT', body }),
  del: <T>(path: string): Promise<T> => apiRequest<T>(path, { method: 'DELETE' }),
}
