import { useEffect } from 'react'
import { Link } from 'react-router-dom'

import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { timeAgo } from '../lib/time'
import { useReports, type ReportStatus } from '../stores/reports'

const STATUS_STYLES: Record<ReportStatus, string> = {
  pending: 'bg-google-yellow/15 text-yellow-700',
  in_progress: 'bg-google-blue/10 text-google-blue',
  ok: 'bg-google-green/10 text-google-green',
  error: 'bg-google-red/10 text-google-red',
  timeout: 'bg-gray-100 text-gray-600',
}

export default function Reports() {
  const visits = useReports((state) => state.visits)
  const loading = useReports((state) => state.loading)
  const error = useReports((state) => state.error)
  const fetchMine = useReports((state) => state.fetchMine)

  useEffect(() => {
    void fetchMine()
  }, [fetchMine])

  return (
    <section className="mx-auto flex w-full max-w-4xl flex-col gap-6 px-6 py-12">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-google-blue">
            Admin review
          </p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-gray-900 sm:text-4xl">
            My reports
          </h1>
          <p className="mt-2 text-sm text-gray-600">
            Pages you have sent to the review queue.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Button
            variant="secondary"
            onClick={() => void fetchMine()}
            disabled={loading}
          >
            {loading ? 'Refreshing…' : 'Refresh'}
          </Button>
          <Link
            className="text-sm font-medium text-google-blue hover:underline"
            to="/"
          >
            ← Back to the feed
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-google-red/20 bg-google-red/5 px-4 py-3">
          <p className="text-sm font-medium text-google-red" role="alert">
            {error}
          </p>
        </div>
      )}

      <Card className="divide-y divide-gray-100">
        {visits.length === 0 && !loading ? (
          <p className="px-6 py-8 text-sm text-gray-500">
            No reports yet. Open a post and choose Report.
          </p>
        ) : (
          visits.map((visit) => (
            <div
              key={visit.id}
              className="flex flex-wrap items-center justify-between gap-3 px-6 py-4"
            >
              <div className="min-w-0">
                <p className="text-sm font-medium text-gray-900">
                  Post #{visit.post_id}
                </p>
                <p className="mt-1 text-xs text-gray-500">
                  Sent {timeAgo(visit.created_at)}
                  {visit.finished_at
                    ? ` · Finished ${timeAgo(visit.finished_at)}`
                    : ''}
                </p>
              </div>
              <span
                className={`rounded-full px-2.5 py-1 text-xs font-medium ${STATUS_STYLES[visit.status]}`}
              >
                {visit.status.replace('_', ' ')}
              </span>
            </div>
          ))
        )}
      </Card>
    </section>
  )
}
