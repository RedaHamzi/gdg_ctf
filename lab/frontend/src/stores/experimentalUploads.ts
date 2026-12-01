import { create } from 'zustand'

import { ApiError, apiFetch, errorMessage } from '../lib/api'
import { useProfile } from './profile'

export interface ExperimentalUploadItem {
  id: number
  filename: string
  url: string
  original_name: string
  size_bytes: number
  created_at: string
}

interface ListResponse {
  uploads: ExperimentalUploadItem[]
  experimental_count: number
}

interface ExperimentalUploadResponse {
  upload: { id: number; filename: string; url: string }
  credits_remaining: number
  experimental_count: number
  batch_diagnostic?: string
}

const UPLOAD_ERRORS: Record<string, string> = {
  no_credits: 'No credits left.',
  limit: 'Upload limit reached.',
  rate_limited: 'Too many requests. Try again shortly.',
  too_large: 'Files must be 2 MB or smaller.',
  unsupported_type: 'Unsupported file type.',
  empty_file: 'The selected file is empty.',
  missing_file: 'Choose a file first.',
}

function friendlyError(error: unknown): string {
  if (error instanceof ApiError && error.error) {
    const mapped = UPLOAD_ERRORS[error.error]
    if (mapped) return mapped
  }
  return errorMessage(error)
}

interface ExperimentalUploadsState {
  uploads: ExperimentalUploadItem[]
  count: number
  diagnostic: string | null
  loading: boolean
  uploading: boolean
  error: string | null
  fetch: () => Promise<void>
  upload: (file: File) => Promise<void>
  reset: () => void
}

let uploadsGeneration = 0

export const useExperimentalUploads = create<ExperimentalUploadsState>((set) => ({
  uploads: [],
  count: 0,
  diagnostic: null,
  loading: false,
  uploading: false,
  error: null,

  fetch: async () => {
    const generation = uploadsGeneration
    set({ loading: true, error: null })
    try {
      const data = await apiFetch<ListResponse>('/upload/experimental/list')
      if (generation !== uploadsGeneration) return
      set({ uploads: data.uploads, count: data.experimental_count, loading: false })
    } catch (error) {
      if (generation !== uploadsGeneration) return
      set({ loading: false, error: friendlyError(error) })
    }
  },

  upload: async (file) => {
    const generation = uploadsGeneration
    set({ uploading: true, error: null })
    try {
      const form = new FormData()
      form.append('file', file)
      const data = await apiFetch<ExperimentalUploadResponse>('/upload/avatar/experimental', {
        method: 'POST',
        body: form,
      })
      // A sign-out while the request was in flight must not repopulate the
      // cleared store with the previous account's rows.
      if (generation !== uploadsGeneration) return
      const item: ExperimentalUploadItem = {
        id: data.upload.id,
        filename: data.upload.filename,
        url: data.upload.url,
        original_name: file.name,
        size_bytes: file.size,
        created_at: new Date().toISOString(),
      }
      set((state) => ({
        uploads: [item, ...state.uploads].slice(0, 8),
        count: data.experimental_count,
        diagnostic: data.batch_diagnostic ?? state.diagnostic,
        uploading: false,
        error: null,
      }))
      useProfile.getState().setCredits(data.credits_remaining)
    } catch (error) {
      if (generation !== uploadsGeneration) return
      set({ uploading: false, error: friendlyError(error) })
      throw error
    }
  },

  reset: () => {
    uploadsGeneration += 1
    set({
      uploads: [],
      count: 0,
      diagnostic: null,
      loading: false,
      uploading: false,
      error: null,
    })
  },
}))
