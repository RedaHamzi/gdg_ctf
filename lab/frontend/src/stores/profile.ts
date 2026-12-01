import { create } from 'zustand'

import { apiFetch, errorMessage } from '../lib/api'

export interface ProfilePost {
  id: number
  title: string
  body_preview: string
  author_username: string
  created_at: string
  comment_count: number
}

export interface UploadItem {
  id: number
  filename: string
  url: string
  original_name: string
  size_bytes: number
  created_at: string
}

export interface ProfileData {
  username: string
  is_self: boolean
  credits_remaining: number | null
  credits_total: number
  posts: ProfilePost[]
  uploads: UploadItem[]
}

interface ProfileResponse {
  profile: ProfileData
}

interface UploadResponse {
  upload: { id: number; filename: string; url: string }
}

interface ProfileState {
  profile: ProfileData | null
  uploads: UploadItem[]
  credits: number
  creditsTotal: number
  loading: boolean
  uploading: boolean
  error: string | null
  fetch: (username: string) => Promise<void>
  upload: (file: File) => Promise<void>
  setCredits: (credits: number) => void
  reset: () => void
}

let profileGeneration = 0

export const useProfile = create<ProfileState>((set, get) => ({
  profile: null,
  uploads: [],
  credits: 0,
  creditsTotal: 0,
  loading: false,
  uploading: false,
  error: null,

  fetch: async (username) => {
    const generation = ++profileGeneration
    // Clear the previous target immediately so one participant's uploads or
    // credit balance can never flash on another participant's profile.
    set({ loading: true, error: null, profile: null, uploads: [] })
    try {
      const data = await apiFetch<ProfileResponse>(`/profile/${encodeURIComponent(username)}`)
      if (generation !== profileGeneration) return
      set({
        profile: data.profile,
        uploads: data.profile.uploads,
        credits: data.profile.credits_remaining ?? 0,
        creditsTotal: data.profile.credits_total,
        loading: false,
        error: null,
      })
    } catch (error) {
      if (generation !== profileGeneration) return
      set({ loading: false, error: errorMessage(error) })
    }
  },

  upload: async (file) => {
    const username = get().profile?.username
    const generation = profileGeneration
    set({ uploading: true, error: null })
    try {
      const form = new FormData()
      form.append('file', file)
      await apiFetch<UploadResponse>('/upload/avatar', { method: 'POST', body: form })
      // If the participant signed out while the upload was in flight, do not
      // repopulate the cleared store with the previous account's profile.
      if (generation === profileGeneration && username) await get().fetch(username)
      set({ uploading: false })
    } catch (error) {
      set({ uploading: false, error: errorMessage(error) })
      throw error
    }
  },

  // The experimental uploader spends the same allowance; keep the visible
  // counter in sync without refetching the whole profile.
  setCredits: (credits) => set({ credits }),

  reset: () => {
    profileGeneration += 1
    set({
      profile: null,
      uploads: [],
      credits: 0,
      creditsTotal: 0,
      loading: false,
      uploading: false,
      error: null,
    })
  },
}))
