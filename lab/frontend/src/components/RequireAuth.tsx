import { useEffect, type ReactNode } from 'react'

import { useAuth } from '../stores/auth'

/**
 * The lab has no signin screen. Unauthenticated visitors are sent to the
 * panel's signin page with a full-page navigation.
 *
 * Behind Caddy both apps share one origin, so VITE_PANEL_ORIGIN stays empty.
 * In split-port development the panel's Vite server runs on another origin
 * (http://localhost:5173); set VITE_PANEL_ORIGIN there.
 */
const PANEL_ORIGIN = import.meta.env.VITE_PANEL_ORIGIN || ''

export function RequireAuth({ children }: { children: ReactNode }) {
  const user = useAuth((state) => state.user)
  const loading = useAuth((state) => state.loading)

  useEffect(() => {
    if (!loading && !user) {
      window.location.href = `${PANEL_ORIGIN}/signin`
    }
  }, [loading, user])

  if (loading || !user) {
    return (
      <div className="mx-auto flex w-full max-w-5xl items-center justify-center px-6 py-24">
        <p className="text-sm text-gray-500">Checking your session…</p>
      </div>
    )
  }

  return <>{children}</>
}
