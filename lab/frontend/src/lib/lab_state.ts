import { apiFetch, readCookie } from './api'

const TRANSPORT_COOKIE = 'editor_pref'
const STATE_KEY = 'ui_state'

/**
 * Move the short-lived editor preference cookie into client state.
 *
 * The cookie is transport only: it is read once and deleted so the preference
 * survives reloads on the client instead of travelling with every request.
 * Re-running is safe, and a missing cookie is a silent no-op.
 */
export async function bootstrapState(): Promise<void> {
  try {
    await apiFetch<void>('/lab/state/init', { method: 'POST' })
  } catch {
    return
  }

  const value = readCookie(TRANSPORT_COOKIE)
  if (!value) return

  localStorage.setItem(STATE_KEY, value)
  document.cookie = `${TRANSPORT_COOKIE}=; Max-Age=0; Path=/; SameSite=Lax`
}

/** Drop the cached preference so a new account never inherits it. */
export function clearState(): void {
  localStorage.removeItem(STATE_KEY)
}
