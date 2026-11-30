/**
 * Minimal typed fetch wrapper for the CTF API.
 *
 * Credentials are always included because authentication uses HttpOnly
 * cookies. CSRF header wiring arrives with the auth phase.
 */

const fallbackBase = `${import.meta.env.BASE_URL.replace(/\/$/, '')}/api`
const API_BASE = (import.meta.env.VITE_API_BASE ?? fallbackBase).replace(/\/$/, '')

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const { headers, ...rest } = init
  const url = `${API_BASE}${path.startsWith('/') ? path : `/${path}`}`
  const isJsonBody = typeof rest.body === 'string'

  const response = await fetch(url, {
    ...rest,
    credentials: 'include',
    headers: {
      Accept: 'application/json',
      ...(isJsonBody ? { 'Content-Type': 'application/json' } : {}),
      ...headers,
    },
  })

  if (!response.ok) {
    let message = response.statusText || `Request failed with status ${response.status}`
    try {
      const payload = (await response.json()) as { error?: string; message?: string }
      message = payload.error ?? payload.message ?? message
    } catch {
      // Non-JSON error response; keep the status text.
    }
    throw new ApiError(response.status, message)
  }

  if (response.status === 204) {
    return undefined as T
  }

  return (await response.json()) as T
}
