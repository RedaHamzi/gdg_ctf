/**
 * Typed fetch wrapper for the CTF API.
 *
 * - Always sends credentials (HttpOnly JWT cookie).
 * - Mirrors the readable `csrf_token` cookie into `X-CSRF-Token` on mutations.
 * - Normalises failures into `ApiError { status, error }`.
 */

const fallbackBase = `${import.meta.env.BASE_URL.replace(/\/$/, '')}/api`
const API_BASE = (import.meta.env.VITE_API_BASE ?? fallbackBase).replace(/\/$/, '')

const CSRF_COOKIE = 'csrf_token'
const CSRF_HEADER = 'X-CSRF-Token'
const MUTATING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])

export class ApiError extends Error {
  readonly status: number
  readonly error: string | null

  constructor(status: number, error: string | null, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.error = error
  }
}

export function readCookie(name: string): string | null {
  const prefix = `${name}=`
  for (const part of document.cookie.split(';')) {
    const entry = part.trim()
    if (entry.startsWith(prefix)) {
      return decodeURIComponent(entry.slice(prefix.length))
    }
  }
  return null
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.error ?? error.message
  if (error instanceof Error) return error.message
  return 'Unexpected error'
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const { headers: initHeaders, ...rest } = init
  const method = (rest.method ?? 'GET').toUpperCase()
  const url = `${API_BASE}${path.startsWith('/') ? path : `/${path}`}`
  const isJsonBody = typeof rest.body === 'string'

  const headers = new Headers(initHeaders)
  headers.set('Accept', 'application/json')
  if (isJsonBody) headers.set('Content-Type', 'application/json')

  if (MUTATING_METHODS.has(method)) {
    const csrf = readCookie(CSRF_COOKIE)
    if (csrf) headers.set(CSRF_HEADER, csrf)
  }

  const response = await fetch(url, {
    ...rest,
    method,
    credentials: 'include',
    headers,
  })

  if (!response.ok) {
    let message = response.statusText || `Request failed with status ${response.status}`
    let code: string | null = null
    try {
      const payload = (await response.json()) as { error?: unknown; message?: unknown }
      if (typeof payload.error === 'string') {
        code = payload.error
        message = payload.error
      } else if (typeof payload.message === 'string') {
        message = payload.message
      }
    } catch {
      // Non-JSON error response; keep the status text.
    }
    throw new ApiError(response.status, code, message)
  }

  if (response.status === 204) {
    return undefined as T
  }

  return (await response.json()) as T
}
