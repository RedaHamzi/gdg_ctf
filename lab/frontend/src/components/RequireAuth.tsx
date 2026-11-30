import { useEffect, type ReactNode } from 'react'

import { useAuth } from '../stores/auth'

const PANEL_SIGNIN_URL = '/signin'

/**
 * The lab has no signin screen. Unauthenticated visitors are sent to the
 * panel's signin page with a full-page navigation (the panel is the auth
 * authority and both apps share one origin behind Caddy).
 */
export function RequireAuth({ children }: { children: ReactNode }) {
  const user = useAuth((state) => state.user)
  const loading = useAuth((state) => state.loading)

  useEffect(() => {
    if (!loading && !user) {
      window.location.href = PANEL_SIGNIN_URL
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
