import { create } from 'zustand'

import { apiFetch, errorMessage } from '../lib/api'

interface BioResponse {
  bio: string
}

interface ProfileBioState {
  bio: string | null
  loading: boolean
  saving: boolean
  error: string | null
  fetch: (username: string) => Promise<void>
  save: (bio: string) => Promise<void>
  reset: () => void
}

let bioGeneration = 0

export const useProfileBio = create<ProfileBioState>((set) => ({
  bio: null,
  loading: false,
  saving: false,
  error: null,

  fetch: async (username) => {
    const generation = ++bioGeneration
    set({ loading: true, error: null, bio: null })
    try {
      const data = await apiFetch<BioResponse>(
        `/profile/${encodeURIComponent(username)}/bio`,
      )
      if (generation !== bioGeneration) return
      set({ bio: data.bio, loading: false })
    } catch (error) {
      if (generation !== bioGeneration) return
      set({ loading: false, error: errorMessage(error) })
    }
  },

  save: async (bio) => {
    const generation = bioGeneration
    set({ saving: true, error: null })
    try {
      const data = await apiFetch<BioResponse>('/profile/bio', {
        method: 'PATCH',
        body: JSON.stringify({ bio }),
      })
      if (generation !== bioGeneration) return
      set({ bio: data.bio, saving: false })
    } catch (error) {
      if (generation === bioGeneration) {
        set({ saving: false, error: errorMessage(error) })
      }
      throw error
    }
  },

  reset: () => {
    bioGeneration += 1
    set({ bio: null, loading: false, saving: false, error: null })
  },
}))
