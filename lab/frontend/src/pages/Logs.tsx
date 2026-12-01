import { useEffect } from 'react'

import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { timeAgo } from '../lib/time'
import { useCdnLogs } from '../stores/cdnLogs'

export default function Logs() {
  const logs = useCdnLogs((state) => state.logs)
  const loading = useCdnLogs((state) => state.loading)
  const error = useCdnLogs((state) => state.error)
  const fetchLogs = useCdnLogs((state) => state.fetch)

  useEffect(() => {
    void fetchLogs()
  }, [fetchLogs])

  return (
    <section className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-6 py-12">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-google-blue">
            CDN
          </p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-gray-900 sm:text-4xl">
            Activity Log
          </h1>
          <p className="mt-2 text-sm text-gray-600">
            Recent widget beacons received by the CDN.
          </p>
        </div>
        <Button
          variant="secondary"
          onClick={() => void fetchLogs()}
          disabled={loading}
        >
          {loading ? 'Refreshing…' : 'Refresh'}
        </Button>
      </div>

      {error && (
        <div className="rounded-xl border border-google-red/20 bg-google-red/5 px-4 py-3">
          <p className="text-sm font-medium text-google-red" role="alert">
            {error}
          </p>
        </div>
      )}

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <thead className="bg-gray-50 text-xs uppercase tracking-wide text-gray-500">
              <tr>
                <th className="px-4 py-3 font-semibold">Time</th>
                <th className="px-4 py-3 font-semibold">Requester</th>
                <th className="px-4 py-3 font-semibold">Data</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {logs.length === 0 && !loading ? (
                <tr>
                  <td className="px-4 py-6 text-sm text-gray-500" colSpan={3}>
                    No beacons yet.
                  </td>
                </tr>
              ) : (
                logs.map((log) => (
                  <tr key={log.id} className="align-top">
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-gray-600">
                      <span title={log.created_at}>{timeAgo(log.created_at)}</span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-gray-600">
                      {log.requester_user_id === null
                        ? 'anonymous'
                        : `user #${log.requester_user_id}`}
                    </td>
                    <td className="px-4 py-3">
                      <code className="block break-all font-mono text-xs leading-relaxed text-gray-700">
                        {log.data_preview || '—'}
                      </code>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </section>
  )
}
