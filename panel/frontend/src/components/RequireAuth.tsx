import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'

import { useAuth } from '../stores/auth'

export function RequireAuth({ children }: { children: ReactNode }) {
  const user = useAuth((state) => state.user)
  const loading = useAuth((state) => state.loading)
  const location = useLocation()

  if (loading) {
    return (
      <div className="mx-auto flex w-full max-w-5xl items-center justify-center px-6 py-24">
        <p className="text-sm text-gray-500">Checking your session…</p>
      </div>
    )
  }

  if (!user) {
    return <Navigate to="/signin" replace state={{ from: location }} />
  }

  return <>{children}</>
}
