import { useEffect, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'

import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { apiFetch, errorMessage } from '../lib/api'
import { timeAgo } from '../lib/time'
import { useAuth } from '../stores/auth'
import { usePostDetail } from '../stores/postDetail'

const COMMENT_MAX = 1000

export default function PostDetail() {
  const { id } = useParams<{ id: string }>()
  const postId = Number(id)
  const validId = Number.isInteger(postId) && postId > 0

  const user = useAuth((state) => state.user)
  const post = usePostDetail((state) => state.post)
  const comments = usePostDetail((state) => state.comments)
  const loading = usePostDetail((state) => state.loading)
  const error = usePostDetail((state) => state.error)
  const fetchPost = usePostDetail((state) => state.fetch)
  const addComment = usePostDetail((state) => state.addComment)

  const [body, setBody] = useState('')
  const [posting, setPosting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [reported, setReported] = useState(false)
  const [reporting, setReporting] = useState(false)
  const [reportError, setReportError] = useState<string | null>(null)

  useEffect(() => {
    // Local form/report state belongs to one post; reset it when the route id
    // changes so a previous post's "Reported" badge or draft cannot leak over.
    setBody('')
    setFormError(null)
    setReported(false)
    setReportError(null)
    if (validId) void fetchPost(postId)
  }, [fetchPost, postId, validId])

  const trimmedBody = body.trim()
  const canComment = trimmedBody.length > 0 && trimmedBody.length <= COMMENT_MAX && !posting

  async function handleComment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canComment) return
    setPosting(true)
    setFormError(null)
    try {
      await addComment(postId, trimmedBody)
      setBody('')
    } catch (commentError) {
      setFormError(errorMessage(commentError))
    } finally {
      setPosting(false)
    }
  }

  async function handleReport() {
    if (reporting || reported) return
    setReporting(true)
    setReportError(null)
    try {
      await apiFetch(`/posts/${postId}/report`, { method: 'POST' })
      setReported(true)
    } catch (reportErrorValue) {
      setReportError(errorMessage(reportErrorValue))
    } finally {
      setReporting(false)
    }
  }

  if (!validId) {
    return (
      <section className="mx-auto w-full max-w-3xl px-6 py-12">
        <Card className="p-8 text-center">
          <p className="text-sm text-gray-600">This post does not exist.</p>
          <Link className="mt-3 inline-block text-sm font-medium text-google-blue hover:underline" to="/">
            ← Back to the feed
          </Link>
        </Card>
      </section>
    )
  }

  return (
    <section className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-6 py-12">
      <Link className="text-sm font-medium text-google-blue hover:underline" to="/">
        ← Back to the feed
      </Link>

      {loading && !post && <p className="text-sm text-gray-500">Loading post…</p>}

      {error && !post && (
        <Card className="p-8 text-center">
          <p className="text-sm text-google-red" role="alert">
            {error}
          </p>
          <Link className="mt-3 inline-block text-sm font-medium text-google-blue hover:underline" to="/">
            Back to the feed
          </Link>
        </Card>
      )}

      {post && (
        <>
          <Card className="flex flex-col gap-4 p-6 sm:p-8">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <h1 className="text-2xl font-semibold tracking-tight text-gray-900 sm:text-3xl">
                  {post.title}
                </h1>
                <p className="mt-2 text-xs text-gray-500">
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

              {post.author_username !== user?.username && (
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

            <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-gray-700">
              {post.body}
            </p>

            {reportError && (
              <p className="text-xs font-medium text-google-red" role="alert">
                {reportError}
              </p>
            )}
          </Card>

          <Card className="flex flex-col gap-5 p-6 sm:p-8">
            <h2 className="text-base font-semibold text-gray-900">
              Comments ({comments.length})
            </h2>

            {comments.length === 0 ? (
              <p className="text-sm text-gray-500">No comments yet.</p>
            ) : (
              <ul className="flex flex-col gap-4">
                {comments.map((comment) => (
                  <li key={comment.id} className="border-t border-gray-100 pt-4 first:border-0 first:pt-0">
                    <p className="text-xs text-gray-500">
                      <Link
                        to={`/profile/${comment.author_username}`}
                        className="font-medium text-gray-700 hover:text-google-blue"
                      >
                        @{comment.author_username}
                      </Link>{' '}
                      · {timeAgo(comment.created_at)}
                    </p>
                    <p className="mt-1 whitespace-pre-wrap break-words text-sm leading-relaxed text-gray-700">
                      {comment.body}
                    </p>
                  </li>
                ))}
              </ul>
            )}

            <form className="flex flex-col gap-3 border-t border-gray-100 pt-5" onSubmit={handleComment}>
              <div className="flex items-center justify-between gap-3">
                <label className="text-sm font-medium text-gray-700" htmlFor="comment-body">
                  Add a comment
                </label>
                <span className="text-xs text-gray-500">
                  {trimmedBody.length} / {COMMENT_MAX}
                </span>
              </div>
              <textarea
                id="comment-body"
                name="body"
                rows={3}
                maxLength={COMMENT_MAX}
                placeholder="Keep it friendly."
                value={body}
                onChange={(event) => setBody(event.target.value)}
                className="w-full resize-y rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm leading-relaxed text-gray-900 placeholder:text-gray-400 focus:border-google-blue focus:outline-none focus:ring-2 focus:ring-google-blue/20"
              />
              {formError && (
                <p className="text-sm font-medium text-google-red" role="alert">
                  {formError}
                </p>
              )}
              <div className="flex justify-end">
                <Button type="submit" disabled={!canComment}>
                  {posting ? 'Commenting…' : 'Comment'}
                </Button>
              </div>
            </form>
          </Card>
        </>
      )}
    </section>
  )
}
