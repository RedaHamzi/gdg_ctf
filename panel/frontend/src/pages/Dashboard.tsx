import { useNavigate } from 'react-router-dom'

import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { useAuth } from '../stores/auth'

// Empty behind Caddy/preview/production (same origin); set in split-port dev.
const LAB_ORIGIN = import.meta.env.VITE_LAB_ORIGIN || ''

export default function Dashboard() {
  const user = useAuth((state) => state.user)
  const navigate = useNavigate()

  if (!user) return null

  return (
    <section className="mx-auto flex w-full max-w-5xl flex-col gap-8 px-6 py-16">
      <div className="space-y-3">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-google-blue">
          Dashboard
        </p>
        <h1 className="text-4xl font-semibold tracking-tight text-gray-900 sm:text-5xl">
          Welcome, {user.username}
        </h1>
        <p className="max-w-2xl text-lg leading-relaxed text-gray-600">
          You are signed in. Browse the challenges, submit flags, and watch the
          leaderboard update live.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <Card className="flex flex-col gap-4 p-6">
          <div>
            <h2 className="text-base font-semibold text-gray-900">Challenge lab</h2>
            <p className="mt-1 text-sm leading-relaxed text-gray-600">
              Open the vulnerable web challenges in the lab.
            </p>
          </div>
          <div>
            <Button onClick={() => window.location.assign(LAB_ORIGIN + '/lab/')}>Open lab</Button>
          </div>
        </Card>

        <Card className="flex flex-col gap-4 p-6">
          <div>
            <h2 className="text-base font-semibold text-gray-900">Submit a flag</h2>
            <p className="mt-1 text-sm leading-relaxed text-gray-600">
              Open the challenge list and submit flags for points.
            </p>
          </div>
          <div>
            <Button variant="secondary" onClick={() => navigate('/submit')}>
              Submit
            </Button>
          </div>
        </Card>
      </div>

      <Card className="p-6">
        <p className="text-sm text-gray-600">
          Signed in as <span className="font-medium text-gray-900">{user.email}</span>.
        </p>
      </Card>
    </section>
  )
}
