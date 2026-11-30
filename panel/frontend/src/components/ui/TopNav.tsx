import { Link } from 'react-router-dom'

const dots = ['bg-google-blue', 'bg-google-red', 'bg-google-yellow', 'bg-google-green'] as const

export interface TopNavProps {
  app: string
}

export function TopNav({ app }: TopNavProps) {
  return (
    <header className="border-b border-gray-200 bg-white/90 backdrop-blur">
      <div className="mx-auto flex h-16 w-full max-w-5xl items-center justify-between px-6">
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

        <span className="rounded-full border border-gray-200 bg-gray-50 px-3 py-1 text-xs font-medium uppercase tracking-wider text-gray-600">
          {app}
        </span>
      </div>
    </header>
  )
}
