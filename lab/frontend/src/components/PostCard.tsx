import { useState } from 'react'
import { Link } from 'react-router-dom'

import { apiFetch, errorMessage } from '../lib/api'
import { timeAgo } from '../lib/time'
import type { PostSummary } from '../stores/posts'
import { Button } from './ui/Button'
import { Card } from './ui/Card'

interface PostCardProps {
  post: PostSummary
  canReport: boolean
}

export function PostCard({ post, canReport }: PostCardProps) {
  const [reported, setReported] = useState(false)
  const [reporting, setReporting] = useState(false)
  const [reportError, setReportError] = useState<string | null>(null)

  async function handleReport() {
    if (reporting || reported) return
    setReporting(true)
    setReportError(null)
    try {
      await apiFetch(`/posts/${post.id}/report`, { method: 'POST' })
      setReported(true)
    } catch (error) {
      setReportError(errorMessage(error))
    } finally {
      setReporting(false)
    }
  }

  return (
    <Card className="flex flex-col gap-4 p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <Link
            to={`/posts/${post.id}`}
            className="text-lg font-semibold tracking-tight text-gray-900 hover:text-google-blue"
          >
            {post.title}
          </Link>
          <p className="mt-1 text-xs text-gray-500">
            by{' '}
            <Link
              to={`/profile/${post.author_username}`}
              className="font-medium text-gray-700 hover:text-google-blue"
            >
              @{post.author_username}
            </Link>{' '}
            · {timeAgo(post.created_at)}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-full border border-gray-200 bg-gray-50 px-2.5 py-1 text-xs font-medium text-gray-600">
            {post.comment_count} {post.comment_count === 1 ? 'comment' : 'comments'}
          </span>
          {canReport && (
            <Button
              variant="secondary"
              size="sm"
              onClick={handleReport}
              disabled={reporting || reported}
            >
              {reported ? 'Reported' : reporting ? 'Reporting…' : 'Report'}
            </Button>
          )}
        </div>
      </div>

      <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-gray-700">
        {post.body_preview}
      </p>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          to={`/posts/${post.id}`}
          className="text-sm font-medium text-google-blue hover:underline"
        >
          Read more →
        </Link>
        {reportError && (
          <span className="text-xs font-medium text-google-red" role="alert">
            {reportError}
          </span>
        )}
      </div>
    </Card>
  )
}
