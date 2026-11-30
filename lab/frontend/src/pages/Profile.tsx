import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'

import { UserContextCache } from '../components/UserContextCache'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { errorMessage } from '../lib/api'
import { timeAgo } from '../lib/time'
import { useAuth } from '../stores/auth'
import { useProfile } from '../stores/profile'
import { useProfileContext } from '../stores/profileContext'

const MAX_UPLOAD_BYTES = 2 * 1024 * 1024

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export default function Profile() {
  const { username: routeUsername } = useParams<{ username: string }>()
  const user = useAuth((state) => state.user)
  const profile = useProfile((state) => state.profile)
  const uploads = useProfile((state) => state.uploads)
  const credits = useProfile((state) => state.credits)
  const creditsTotal = useProfile((state) => state.creditsTotal)
  const loading = useProfile((state) => state.loading)
  const uploading = useProfile((state) => state.uploading)
  const error = useProfile((state) => state.error)
  const fetchProfile = useProfile((state) => state.fetch)
  const uploadAvatar = useProfile((state) => state.upload)
  const context = useProfileContext((state) => state.context)
  const fetchContext = useProfileContext((state) => state.fetch)
  const resetContext = useProfileContext((state) => state.reset)

  const target = routeUsername ?? user?.username ?? ''
  const isSelf = Boolean(profile?.is_self)

  const fileInput = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [localError, setLocalError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    // A file chosen on one profile must not follow the participant to another.
    setFile(null)
    setLocalError(null)
    setNotice(null)
    if (fileInput.current) fileInput.current.value = ''
    if (target) void fetchProfile(target)
  }, [fetchProfile, target])

  useEffect(() => {
    // Context belongs to the signed-in participant, never to a visited profile.
    if (!user || target.toLowerCase() !== user.username) {
      resetContext()
      return
    }
    void fetchContext()
  }, [fetchContext, resetContext, target, user])

  function handleFileChange(selected: File | null) {
    setNotice(null)
    if (!selected) {
      setFile(null)
      setLocalError(null)
      return
    }
    if (selected.size > MAX_UPLOAD_BYTES) {
      setFile(null)
      setLocalError('Files must be 2 MB or smaller.')
      if (fileInput.current) fileInput.current.value = ''
      return
    }
    setLocalError(null)
    setFile(selected)
  }

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file || uploading) return
    setLocalError(null)
    setNotice(null)
    try {
      await uploadAvatar(file)
      setFile(null)
      if (fileInput.current) fileInput.current.value = ''
      setNotice('Upload complete.')
    } catch (uploadError) {
      setLocalError(errorMessage(uploadError))
    }
  }

  if (!target) return null

  return (
    <section className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-6 py-12">
      {isSelf && context && <UserContextCache traceId={context.trace_id} />}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-google-blue">
            {isSelf ? 'Your profile' : 'Participant'}
          </p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-gray-900 sm:text-4xl">
            @{profile?.username ?? target}
          </h1>
          {isSelf && <p className="mt-1 text-sm text-gray-600">This is you.</p>}
        </div>
        <Link className="text-sm font-medium text-google-blue hover:underline" to="/">
          ← Back to the feed
        </Link>
      </div>

      {loading && !profile && <p className="text-sm text-gray-500">Loading profile…</p>}

      {error && (
        <div className="rounded-xl border border-google-red/20 bg-google-red/5 px-4 py-3">
          <p className="text-sm font-medium text-google-red" role="alert">
            {error}
          </p>
        </div>
      )}

      {isSelf && (
        <Card className="flex flex-col gap-4 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-gray-900">Avatar upload</h2>
            <span className="rounded-full border border-gray-200 bg-gray-50 px-3 py-1 text-xs font-medium text-gray-600">
              {credits} / {creditsTotal || 5} credits
            </span>
          </div>

          <p className="text-sm leading-relaxed text-gray-600">
            PNG, JPEG, GIF, WebP, or plain text. Maximum 2 MB. Files are stored
            with a random name and served with the sniffed content type.
          </p>

          <form className="flex flex-col gap-3 sm:flex-row sm:items-center" onSubmit={handleUpload}>
            <input
              ref={fileInput}
              type="file"
              accept="image/png,image/jpeg,image/gif,image/webp,text/plain"
              onChange={(event) => handleFileChange(event.target.files?.[0] ?? null)}
              className="block w-full text-sm text-gray-600 file:mr-3 file:rounded-lg file:border-0 file:bg-gray-100 file:px-3 file:py-2 file:text-sm file:font-medium file:text-gray-700 hover:file:bg-gray-200"
            />
            <Button type="submit" disabled={!file || uploading}>
              {uploading ? 'Uploading…' : 'Upload'}
            </Button>
          </form>

          {localError && (
            <p className="text-sm font-medium text-google-red" role="alert">
              {localError}
            </p>
          )}
          {notice && <p className="text-sm font-medium text-google-green">{notice}</p>}
        </Card>
      )}

      {isSelf && (
        <Card className="flex flex-col gap-3 p-6">
          <h2 className="text-base font-semibold text-gray-900">Recent uploads</h2>
          {uploads.length === 0 ? (
            <p className="text-sm text-gray-500">No uploads yet.</p>
          ) : (
            <ul className="flex flex-col gap-2">
              {uploads.map((upload) => (
                <li key={upload.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                  <a
                    href={upload.url}
                    target="_blank"
                    rel="noreferrer"
                    className="min-w-0 truncate font-medium text-google-blue hover:underline"
                  >
                    {upload.filename}
                  </a>
                  <span className="text-xs text-gray-500">
                    {formatBytes(upload.size_bytes)} · {timeAgo(upload.created_at)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      <Card className="flex flex-col gap-3 p-6">
        <h2 className="text-base font-semibold text-gray-900">Recent posts</h2>
        {profile && profile.posts.length === 0 ? (
          <p className="text-sm text-gray-500">No posts yet.</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {profile?.posts.map((post) => (
              <li key={post.id} className="border-t border-gray-100 pt-3 first:border-0 first:pt-0">
                <Link
                  to={`/posts/${post.id}`}
                  className="text-sm font-semibold text-gray-900 hover:text-google-blue"
                >
                  {post.title}
                </Link>
                <p className="mt-1 text-xs text-gray-500">
                  {timeAgo(post.created_at)} · {post.comment_count}{' '}
                  {post.comment_count === 1 ? 'comment' : 'comments'}
                </p>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </section>
  )
}
