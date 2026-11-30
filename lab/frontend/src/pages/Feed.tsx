import { useEffect, useState, type FormEvent } from 'react'

import { PostCard } from '../components/PostCard'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Input } from '../components/ui/Input'
import { errorMessage } from '../lib/api'
import { useAuth } from '../stores/auth'
import { usePosts } from '../stores/posts'

const TITLE_MAX = 120
const BODY_MAX = 4000

export default function Feed() {
  const user = useAuth((state) => state.user)
  const posts = usePosts((state) => state.posts)
  const loading = usePosts((state) => state.loading)
  const error = usePosts((state) => state.error)
  const nextBefore = usePosts((state) => state.nextBefore)
  const fetchFeed = usePosts((state) => state.fetch)
  const fetchMore = usePosts((state) => state.fetchMore)
  const createPost = usePosts((state) => state.create)

  const [title, setTitle] = useState('')
  const [body, setBody] = useState('')
  const [posting, setPosting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  useEffect(() => {
    void fetchFeed()
  }, [fetchFeed])

  const trimmedTitle = title.trim()
  const trimmedBody = body.trim()
  const canPost =
    trimmedTitle.length > 0 &&
    trimmedTitle.length <= TITLE_MAX &&
    trimmedBody.length > 0 &&
    trimmedBody.length <= BODY_MAX &&
    !posting

  async function handlePost(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canPost) return
    setPosting(true)
    setFormError(null)
    try {
      await createPost(trimmedTitle, trimmedBody)
      setTitle('')
      setBody('')
    } catch (postError) {
      setFormError(errorMessage(postError))
    } finally {
      setPosting(false)
    }
  }

  return (
    <section className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-6 py-12">
      <div className="space-y-2">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-google-blue">
          Community feed
        </p>
        <h1 className="text-3xl font-semibold tracking-tight text-gray-900 sm:text-4xl">
          What is everyone building?
        </h1>
        <p className="text-sm leading-relaxed text-gray-600">
          Share a thought, ask a question, or show off your progress. Everything
          here is rendered as plain text.
        </p>
      </div>

      <Card className="p-5 sm:p-6">
        <form className="flex flex-col gap-4" onSubmit={handlePost}>
          <div className="flex flex-col gap-1.5">
            <div className="flex items-center justify-between gap-3">
              <label className="text-sm font-medium text-gray-700" htmlFor="post-title">
                Title
              </label>
              <span className="text-xs text-gray-500">
                {trimmedTitle.length} / {TITLE_MAX}
              </span>
            </div>
            <Input
              id="post-title"
              name="title"
              placeholder="A short, clear title"
              maxLength={TITLE_MAX}
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <div className="flex items-center justify-between gap-3">
              <label className="text-sm font-medium text-gray-700" htmlFor="post-body">
                Body
              </label>
              <span className="text-xs text-gray-500">
                {trimmedBody.length} / {BODY_MAX}
              </span>
            </div>
            <textarea
              id="post-body"
              name="body"
              rows={4}
              maxLength={BODY_MAX}
              placeholder="What is on your mind?"
              value={body}
              onChange={(event) => setBody(event.target.value)}
              className="w-full resize-y rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm leading-relaxed text-gray-900 placeholder:text-gray-400 focus:border-google-blue focus:outline-none focus:ring-2 focus:ring-google-blue/20"
            />
          </div>

          {formError && (
            <p className="rounded-lg bg-google-red/10 px-3 py-2 text-sm text-google-red" role="alert">
              {formError}
            </p>
          )}

          <div className="flex items-center justify-end">
            <Button type="submit" disabled={!canPost}>
              {posting ? 'Posting…' : 'Post'}
            </Button>
          </div>
        </form>
      </Card>

      {error && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-google-red/20 bg-google-red/5 px-4 py-3">
          <p className="text-sm font-medium text-google-red" role="alert">
            {error}
          </p>
          <Button variant="secondary" size="sm" onClick={() => void fetchFeed()}>
            Retry
          </Button>
        </div>
      )}

      <div className="flex flex-col gap-4">
        {loading && posts.length === 0 && (
          <p className="text-sm text-gray-500">Loading posts…</p>
        )}

        {!loading && posts.length === 0 && !error && (
          <Card className="p-8 text-center">
            <p className="text-sm text-gray-600">
              No posts yet. Be the first to share something.
            </p>
          </Card>
        )}

        {posts.map((post) => (
          <PostCard
            key={post.id}
            post={post}
            canReport={post.author_username !== user?.username}
          />
        ))}

        {nextBefore && (
          <div className="flex justify-center">
            <Button
              variant="secondary"
              onClick={() => void fetchMore()}
              disabled={loading}
            >
              {loading ? 'Loading…' : 'Load more'}
            </Button>
          </div>
        )}
      </div>
    </section>
  )
}
