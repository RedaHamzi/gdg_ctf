import { useEffect, useRef, useState, type FormEvent } from 'react'

import { ApiError, errorMessage } from '../lib/api'
import { useReports } from '../stores/reports'
import { Button } from './ui/Button'
import { Input } from './ui/Input'

interface ReportDialogProps {
  open: boolean
  postId: number
  onClose: () => void
}

export function ReportDialog({ open, postId, onClose }: ReportDialogProps) {
  const submit = useReports((state) => state.submit)
  const submitting = useReports((state) => state.submitting)
  const inputRef = useRef<HTMLInputElement>(null)
  const [url, setUrl] = useState('')
  const [notice, setNotice] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    setUrl(`${window.location.origin}/lab/posts/${postId}`)
    setNotice(null)
    setError(null)
    const timer = window.setTimeout(() => inputRef.current?.focus(), 0)
    return () => window.clearTimeout(timer)
  }, [open, postId])

  useEffect(() => {
    if (!open) return
    function handleKey(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [open, onClose])

  if (!open) return null

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const target = url.trim()
    if (!target) {
      setError('Enter the URL to report.')
      return
    }
    setError(null)
    try {
      await submit(postId, target)
      setNotice('Reported. Admin will review shortly.')
    } catch (submitError) {
      if (submitError instanceof ApiError && submitError.status === 429) {
        setError("You've reported too many times recently.")
      } else if (
        submitError instanceof ApiError &&
        submitError.error === 'invalid_url'
      ) {
        setError('That URL is not a lab page on this host.')
      } else {
        setError(errorMessage(submitError))
      }
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-gray-900/40 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="report-dialog-title"
        className="w-full max-w-lg rounded-2xl border border-gray-200 bg-white p-6 shadow-xl"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2
              id="report-dialog-title"
              className="text-lg font-semibold tracking-tight text-gray-900"
            >
              Report to admin
            </h2>
            <p className="mt-1 text-sm text-gray-600">
              The admin will open this URL in a review browser.
            </p>
          </div>
          <Button variant="ghost" size="sm" onClick={onClose} aria-label="Close">
            ✕
          </Button>
        </div>

        <form className="mt-5 flex flex-col gap-3" onSubmit={handleSubmit}>
          <label
            className="text-sm font-medium text-gray-800"
            htmlFor="report-url"
          >
            URL
          </label>
          <Input
            id="report-url"
            ref={inputRef}
            value={url}
            maxLength={2000}
            autoComplete="off"
            spellCheck={false}
            onChange={(event) => setUrl(event.target.value)}
            disabled={Boolean(notice) || submitting}
          />

          {error && (
            <p className="text-sm font-medium text-google-red" role="alert">
              {error}
            </p>
          )}
          {notice && (
            <p className="text-sm font-medium text-google-green" role="status">
              {notice}
            </p>
          )}

          <div className="mt-2 flex justify-end gap-2">
            <Button variant="secondary" onClick={onClose}>
              {notice ? 'Done' : 'Cancel'}
            </Button>
            {!notice && (
              <Button type="submit" disabled={submitting}>
                {submitting ? 'Reporting…' : 'Report'}
              </Button>
            )}
          </div>
        </form>
      </div>
    </div>
  )
}
