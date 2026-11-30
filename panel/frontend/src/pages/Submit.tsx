import { useEffect } from 'react'
import { Link } from 'react-router-dom'

import { ChallengeCard } from '../components/ChallengeCard'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { cn } from '../lib/cn'
import { useAuth } from '../stores/auth'
import { useChallenges, type Category } from '../stores/challenges'
import { useLeaderboard } from '../stores/leaderboard'

const categoryMeta: Record<Category, { label: string; bar: string }> = {
  easy: { label: 'Easy', bar: 'bg-google-green' },
  medium: { label: 'Medium', bar: 'bg-google-yellow' },
  hard: { label: 'Hard', bar: 'bg-google-red' },
}

function SkeletonCard() {
  return (
    <Card className="animate-pulse p-5">
      <div className="flex items-center gap-3">
        <div className="h-6 w-16 rounded-full bg-gray-200" />
        <div className="space-y-2">
          <div className="h-4 w-40 rounded bg-gray-200" />
          <div className="h-3 w-20 rounded bg-gray-100" />
        </div>
      </div>
    </Card>
  )
}

export default function Submit() {
  const user = useAuth((state) => state.user)
  const challenges = useChallenges((state) => state.challenges)
  const progress = useChallenges((state) => state.progress)
  const challengesLoading = useChallenges((state) => state.loading)
  const challengesError = useChallenges((state) => state.error)
  const fetchAll = useChallenges((state) => state.fetchAll)
  const submitFlag = useChallenges((state) => state.submitFlag)

  const entries = useLeaderboard((state) => state.entries)
  const leaderboardLoading = useLeaderboard((state) => state.loading)
  const leaderboardError = useLeaderboard((state) => state.error)
  const fetchLeaderboard = useLeaderboard((state) => state.fetch)

  useEffect(() => {
    void Promise.all([fetchAll(), fetchLeaderboard()])
  }, [fetchAll, fetchLeaderboard])

  const maxScore = challenges.reduce((sum, challenge) => sum + challenge.points, 0) || 85
  const error = challengesError ?? leaderboardError
  const showSkeleton = challengesLoading && challenges.length === 0

  async function handleSubmit(slug: string, flag: string) {
    const result = await submitFlag(slug, flag)
    if (result.correct && !result.already_solved) {
      // Refresh the sidebar and header in the background; the card stays
      // mounted so its inline success state and 2s auto-collapse survive.
      void Promise.all([fetchAll(), fetchLeaderboard()])
    }
    return result
  }

  return (
    <section className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-6 py-10">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-google-blue">
            Panel
          </p>
          <h1 className="text-3xl font-semibold tracking-tight text-gray-900 sm:text-4xl">
            Challenges
          </h1>
        </div>
        <div className="inline-flex items-center gap-2 self-start rounded-full border border-gray-200 bg-white px-4 py-2 text-sm font-medium text-gray-700 shadow-card sm:self-auto">
          {progress ? (
            <>
              <span>
                Score: <span className="text-gray-900">{progress.total_score}</span> / {maxScore}
              </span>
              <span className="text-gray-300" aria-hidden="true">
                ·
              </span>
              <span>
                Rank: <span className="text-gray-900">#{progress.rank}</span>
              </span>
            </>
          ) : (
            <span className="text-gray-400">Loading stats…</span>
          )}
        </div>
      </div>

      {error && (
        <div className="flex flex-col gap-3 rounded-xl border border-google-red/20 bg-google-red/5 px-4 py-3 text-sm text-google-red sm:flex-row sm:items-center sm:justify-between">
          <span>{error}</span>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => void Promise.all([fetchAll(), fetchLeaderboard()])}
          >
            Retry
          </Button>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-4">
          {showSkeleton
            ? Array.from({ length: 6 }, (_, index) => <SkeletonCard key={index} />)
            : challenges.map((challenge) => (
                <ChallengeCard
                  key={challenge.slug}
                  challenge={challenge}
                  onSubmit={handleSubmit}
                />
              ))}
          {!showSkeleton && challenges.length === 0 && !error && (
            <Card className="p-6 text-sm text-gray-600">
              No challenges are available yet. Ask an organiser to run{' '}
              <code className="rounded bg-gray-100 px-1.5 py-0.5 text-xs">flask seed-challenges</code>.
            </Card>
          )}
        </div>

        <aside className="space-y-6 lg:sticky lg:top-6 lg:self-start">
          <Card className="p-5">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-base font-semibold text-gray-900">Leaderboard</h2>
              <Link
                to="/leaderboard"
                className="text-xs font-medium text-google-blue hover:underline"
              >
                View all →
              </Link>
            </div>

            <ol className="mt-4 space-y-2">
              {leaderboardLoading && entries.length === 0
                ? Array.from({ length: 5 }, (_, index) => (
                    <li key={index} className="flex animate-pulse items-center gap-3">
                      <div className="h-4 w-4 rounded bg-gray-200" />
                      <div className="h-4 flex-1 rounded bg-gray-100" />
                      <div className="h-4 w-8 rounded bg-gray-200" />
                    </li>
                  ))
                : entries.slice(0, 10).map((entry) => {
                    const isCurrent = entry.username === user?.username
                    return (
                      <li
                        key={entry.username}
                        className={cn(
                          'flex items-center justify-between gap-3 rounded-lg px-2 py-1.5 text-sm',
                          isCurrent ? 'bg-google-blue/10 font-semibold text-google-blue' : 'text-gray-700',
                        )}
                      >
                        <span className="flex min-w-0 items-center gap-2">
                          <span className="w-5 shrink-0 text-right text-xs text-gray-400">
                            {entry.rank}
                          </span>
                          <span className="truncate">{entry.username}</span>
                        </span>
                        <span className="shrink-0 tabular-nums">{entry.total_score}</span>
                      </li>
                    )
                  })}
              {!leaderboardLoading && entries.length === 0 && (
                <li className="py-2 text-sm text-gray-500">No solves yet.</li>
              )}
            </ol>

            <Link
              to="/leaderboard"
              className="mt-4 inline-block text-sm font-medium text-google-blue hover:underline"
            >
              View full leaderboard →
            </Link>
          </Card>

          <Card className="p-5">
            <h2 className="text-base font-semibold text-gray-900">Your progress</h2>
            {progress ? (
              <div className="mt-4 space-y-4">
                {(Object.keys(categoryMeta) as Category[]).map((category) => {
                  const meta = categoryMeta[category]
                  const data = progress.per_category[category]
                  const percent = data.total > 0 ? Math.round((data.solved / data.total) * 100) : 0
                  return (
                    <div key={category} className="space-y-1.5">
                      <div className="flex items-center justify-between text-sm">
                        <span className="font-medium text-gray-700">{meta.label}</span>
                        <span className="tabular-nums text-gray-500">
                          {data.solved}/{data.total}
                        </span>
                      </div>
                      <div
                        className="h-2 overflow-hidden rounded-full bg-gray-100"
                        role="progressbar"
                        aria-valuemin={0}
                        aria-valuemax={data.total}
                        aria-valuenow={data.solved}
                        aria-label={`${meta.label} progress`}
                      >
                        <div
                          className={cn('h-full rounded-full transition-all', meta.bar)}
                          style={{ width: `${percent}%` }}
                        />
                      </div>
                    </div>
                  )
                })}
                <p className="border-t border-gray-100 pt-3 text-xs text-gray-500">
                  {progress.submissions_count} submission
                  {progress.submissions_count === 1 ? '' : 's'} so far
                </p>
              </div>
            ) : (
              <div className="mt-4 space-y-4">
                {Array.from({ length: 3 }, (_, index) => (
                  <div key={index} className="animate-pulse space-y-2">
                    <div className="h-3 w-20 rounded bg-gray-200" />
                    <div className="h-2 rounded-full bg-gray-100" />
                  </div>
                ))}
              </div>
            )}
          </Card>
        </aside>
      </div>
    </section>
  )
}
