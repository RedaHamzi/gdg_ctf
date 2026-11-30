import { useEffect } from 'react'

import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { cn } from '../lib/cn'
import { useAuth } from '../stores/auth'
import { useLeaderboard } from '../stores/leaderboard'

export default function Leaderboard() {
  const user = useAuth((state) => state.user)
  const entries = useLeaderboard((state) => state.entries)
  const updatedAt = useLeaderboard((state) => state.updatedAt)
  const loading = useLeaderboard((state) => state.loading)
  const error = useLeaderboard((state) => state.error)
  const fetchLeaderboard = useLeaderboard((state) => state.fetch)

  useEffect(() => {
    void fetchLeaderboard()
    const interval = window.setInterval(() => {
      void fetchLeaderboard()
    }, 30_000)
    return () => window.clearInterval(interval)
  }, [fetchLeaderboard])

  const showSkeleton = loading && entries.length === 0

  return (
    <section className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-6 py-10">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-google-blue">
            Scoreboard
          </p>
          <h1 className="text-3xl font-semibold tracking-tight text-gray-900 sm:text-4xl">
            Leaderboard
          </h1>
          <p className="text-sm text-gray-500">
            Ranked by score; ties go to whoever reached the score first.
          </p>
        </div>
        <div className="flex items-center gap-3 self-start sm:self-auto">
          <span className="text-xs text-gray-500">
            {updatedAt ? `Updated ${new Date(updatedAt).toLocaleTimeString()}` : 'Not loaded yet'}
          </span>
          <Button size="sm" variant="secondary" onClick={() => void fetchLeaderboard()} disabled={loading}>
            {loading ? 'Refreshing…' : 'Refresh'}
          </Button>
        </div>
      </div>

      {error && (
        <div className="flex flex-col gap-3 rounded-xl border border-google-red/20 bg-google-red/5 px-4 py-3 text-sm text-google-red sm:flex-row sm:items-center sm:justify-between">
          <span>{error}</span>
          <Button size="sm" variant="secondary" onClick={() => void fetchLeaderboard()}>
            Retry
          </Button>
        </div>
      )}

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[520px] text-left text-sm">
            <thead className="border-b border-gray-200 bg-gray-50 text-xs uppercase tracking-wider text-gray-500">
              <tr>
                <th scope="col" className="px-5 py-3 font-semibold">
                  Rank
                </th>
                <th scope="col" className="px-5 py-3 font-semibold">
                  Username
                </th>
                <th scope="col" className="px-5 py-3 text-right font-semibold">
                  Score
                </th>
                <th scope="col" className="px-5 py-3 text-right font-semibold">
                  Solved
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {showSkeleton &&
                Array.from({ length: 5 }, (_, index) => (
                  <tr key={index} className="animate-pulse">
                    <td className="px-5 py-3">
                      <div className="h-4 w-6 rounded bg-gray-200" />
                    </td>
                    <td className="px-5 py-3">
                      <div className="h-4 w-32 rounded bg-gray-100" />
                    </td>
                    <td className="px-5 py-3">
                      <div className="ml-auto h-4 w-10 rounded bg-gray-200" />
                    </td>
                    <td className="px-5 py-3">
                      <div className="ml-auto h-4 w-8 rounded bg-gray-100" />
                    </td>
                  </tr>
                ))}

              {!showSkeleton &&
                entries.map((entry) => {
                  const isCurrent = entry.username === user?.username
                  return (
                    <tr
                      key={entry.username}
                      className={cn(
                        isCurrent ? 'bg-google-blue/10 font-semibold text-google-blue' : 'text-gray-700',
                      )}
                    >
                      <td className="px-5 py-3 tabular-nums">{entry.rank}</td>
                      <td className="px-5 py-3">
                        <span className="flex items-center gap-2">
                          {entry.username}
                          {isCurrent && (
                            <span className="rounded-full bg-google-blue px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-white">
                              You
                            </span>
                          )}
                        </span>
                      </td>
                      <td className="px-5 py-3 text-right tabular-nums">{entry.total_score}</td>
                      <td className="px-5 py-3 text-right tabular-nums">{entry.solved_count}</td>
                    </tr>
                  )
                })}

              {!showSkeleton && entries.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-5 py-10 text-center text-sm text-gray-500">
                    No solves yet — be the first on the board.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </section>
  )
}
