import { Link, useNavigate } from 'react-router-dom'

import { useAuth } from '../../stores/auth'
import { Button } from './Button'

const dots = ['bg-google-blue', 'bg-google-red', 'bg-google-yellow', 'bg-google-green'] as const

const navLink =
  'rounded-lg px-2.5 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-google-blue/40'

// Empty behind Caddy/preview/production (same origin); set to the lab origin
// in split-port development, mirroring the lab's VITE_PANEL_ORIGIN pattern.
const LAB_ORIGIN = import.meta.env.VITE_LAB_ORIGIN || ''

export interface TopNavProps {
  app: string
}

export function TopNav({ app }: TopNavProps) {
  const user = useAuth((state) => state.user)
  const signout = useAuth((state) => state.signout)
  const navigate = useNavigate()

  async function handleSignOut() {
    await signout()
    navigate('/signin', { replace: true })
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
          <Link to="/submit" className={navLink}>
            Submit
          </Link>
          <Link to="/leaderboard" className={navLink}>
            Leaderboard
          </Link>
          <Button size="sm" onClick={() => window.location.assign(LAB_ORIGIN + '/lab/')}>
            Go to Lab →
          </Button>

          {user ? (
            <>
              <span className="hidden text-sm text-gray-600 sm:inline">{user.username}</span>
              <Button size="sm" variant="secondary" onClick={handleSignOut}>
                Sign out
              </Button>
            </>
          ) : (
            <>
              <Button size="sm" variant="ghost" onClick={() => navigate('/signin')}>
                Sign in
              </Button>
              <Button size="sm" onClick={() => navigate('/signup')}>
                Sign up
              </Button>
            </>
          )}

          <span className="hidden rounded-full border border-gray-200 bg-gray-50 px-3 py-1 text-xs font-medium uppercase tracking-wider text-gray-600 md:inline">
            {app}
          </span>
        </div>
      </div>
    </header>
  )
}
