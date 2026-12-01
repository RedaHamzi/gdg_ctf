import { useEffect, useRef, useState, type FormEvent } from 'react'

import { timeAgo } from '../lib/time'
import { useExperimentalUploads } from '../stores/experimentalUploads'
import { Button } from './ui/Button'
import { Card } from './ui/Card'

const MAX_UPLOAD_BYTES = 2 * 1024 * 1024
const UPLOAD_CAP = 8

export function ExperimentalUploader() {
  const uploads = useExperimentalUploads((state) => state.uploads)
  const count = useExperimentalUploads((state) => state.count)
  const diagnostic = useExperimentalUploads((state) => state.diagnostic)
  const uploading = useExperimentalUploads((state) => state.uploading)
  const storeError = useExperimentalUploads((state) => state.error)
  const fetchUploads = useExperimentalUploads((state) => state.fetch)
  const uploadFile = useExperimentalUploads((state) => state.upload)

  const fileInput = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [localError, setLocalError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    void fetchUploads()
  }, [fetchUploads])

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
    // One click sends one file; nothing here fires a batch of requests.
    if (!file || uploading) return
    setNotice(null)
    try {
      await uploadFile(file)
      setFile(null)
      if (fileInput.current) fileInput.current.value = ''
      setNotice('Upload complete.')
    } catch {
      // The store exposes a human-readable message next to the form.
    }
  }

  const message = localError ?? storeError

  return (
    <Card className="flex flex-col gap-3 p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="text-base font-semibold text-gray-900">Experimental Uploader</h2>
          <span className="rounded-full border border-gray-200 bg-gray-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-gray-500">
            Beta
          </span>
        </div>
        <span className="text-xs tabular-nums text-gray-500">
          {count} / {UPLOAD_CAP}
        </span>
      </div>

      <p className="text-sm leading-relaxed text-gray-600">
        Kept for comparison with the standard uploader. Same file rules: PNG,
        JPEG, GIF, WebP, or plain text, up to 2 MB.
      </p>

      <form className="flex flex-col gap-3 sm:flex-row sm:items-center" onSubmit={handleUpload}>
        <input
          ref={fileInput}
          type="file"
          accept="image/png,image/jpeg,image/gif,image/webp,text/plain"
          onChange={(event) => handleFileChange(event.target.files?.[0] ?? null)}
          className="block w-full text-sm text-gray-600 file:mr-3 file:rounded-lg file:border-0 file:bg-gray-100 file:px-3 file:py-2 file:text-sm file:font-medium file:text-gray-700 hover:file:bg-gray-200"
          aria-label="Experimental upload file"
        />
        <Button type="submit" variant="secondary" disabled={!file || uploading}>
          {uploading ? 'Uploading…' : 'Upload'}
        </Button>
      </form>

      {message && (
        <p className="text-sm font-medium text-google-red" role="alert">
          {message}
        </p>
      )}
      {notice && <p className="text-sm font-medium text-google-green">{notice}</p>}

      {diagnostic && (
        <div className="flex flex-col gap-1 border-t border-gray-100 pt-3">
          <span className="text-xs font-medium text-gray-500">Batch diagnostic</span>
          <pre className="overflow-x-auto rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 font-mono text-xs text-gray-700">
            {diagnostic}
          </pre>
        </div>
      )}

      <div className="flex flex-col gap-2 border-t border-gray-100 pt-3">
        <h3 className="text-sm font-semibold text-gray-900">Recent experimental uploads</h3>
        {uploads.length === 0 ? (
          <p className="text-sm text-gray-500">No experimental uploads yet.</p>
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
                <span className="text-xs text-gray-500">{timeAgo(upload.created_at)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  )
}
