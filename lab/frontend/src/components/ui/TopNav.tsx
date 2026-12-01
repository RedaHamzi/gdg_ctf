import { Link, NavLink } from 'react-router-dom'

import { cn } from '../../lib/cn'
import { useAuth } from '../../stores/auth'
import { Button } from './Button'

const dots = ['bg-google-blue', 'bg-google-red', 'bg-google-yellow', 'bg-google-green'] as const

const navLink =
  'rounded-lg px-2.5 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-google-blue/40'

const activeLink = 'bg-gray-100 text-gray-900'

// Empty behind Caddy/preview/production (same origin); set to the panel origin
// in split-port development, matching the RequireAuth redirect behaviour.
const PANEL_ORIGIN = import.meta.env.VITE_PANEL_ORIGIN || ''

export interface TopNavProps {
  app: string
}

export function TopNav({ app }: TopNavProps) {
  const user = useAuth((state) => state.user)
  const signout = useAuth((state) => state.signout)

  function handleSignOut() {
    // The panel is the auth authority; the lab can only clear its local view.
    signout()
    window.location.assign(`${PANEL_ORIGIN}/signin`)
  }

  return (
    <header className="border-b border-gray-200 bg-white/90 backdrop-blur">
      <div className="mx-auto flex min-h-16 w-full max-w-5xl flex-wrap items-center justify-between gap-x-4 gap-y-2 px-6 py-2">
        <Link
          to="/"
          className="flex items-center gap-3 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-google-blue/40 focus-visible:ring-offset-2"
        >
          <span className="flex gap-1" aria-hidden="true">
            {dots.map((dot) => (
              <span key={dot} className={`h-2.5 w-2.5 rounded-full ${dot}`} />
            ))}
          </span>
          <span className="text-sm font-semibold tracking-tight text-gray-900 sm:text-base">
            GDG Algiers CTF
          </span>
        </Link>

        <div className="flex flex-wrap items-center justify-end gap-1.5 sm:gap-2">
          <NavLink
            to="/"
            end
            className={({ isActive }) => cn(navLink, isActive && activeLink)}
          >
            Home
          </NavLink>
          <NavLink
            to="/profile"
            className={({ isActive }) => cn(navLink, isActive && activeLink)}
          >
            Profile
          </NavLink>
          <NavLink
            to="/logs"
            className={({ isActive }) => cn(navLink, isActive && activeLink)}
          >
            Logs
          </NavLink>

          {user ? (
            <>
              <span className="hidden text-sm text-gray-600 sm:inline">
                {user.username}
              </span>
              <Button
                variant="ghost"
                size="sm"
                onClick={handleSignOut}
              >
                Sign out
              </Button>
              <Button
                size="sm"
                onClick={() => window.location.assign(`${PANEL_ORIGIN}/submit`)}
              >
                Go to Submit →
              </Button>
            </>
          ) : (
            <a
              href={`${PANEL_ORIGIN}/signin`}
              className={navLink}
            >
              Sign in
            </a>
          )}

          <span className="hidden rounded-full border border-gray-200 bg-gray-50 px-3 py-1 text-xs font-medium uppercase tracking-wider text-gray-600 md:inline">
            {app}
          </span>
        </div>
      </div>
    </header>
  )
}
