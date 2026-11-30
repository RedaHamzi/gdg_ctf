import { create } from 'zustand'

import { apiFetch } from '../lib/api'

export interface ProfileContext {
  theme: string
  locale: string
  layout: string
  trace_id: string
  notifications: { email: boolean; push: boolean }
}

interface ContextResponse {
  context: ProfileContext
}

interface ProfileContextState {
  context: ProfileContext | null
  loading: boolean
  fetch: () => Promise<void>
  reset: () => void
}

let contextGeneration = 0

export const useProfileContext = create<ProfileContextState>((set) => ({
  context: null,
  loading: false,

  fetch: async () => {
    const generation = ++contextGeneration
    set({ loading: true })
    try {
      const data = await apiFetch<ContextResponse>('/profile/context')
      if (generation !== contextGeneration) return
      set({ context: data.context, loading: false })
    } catch {
      // Context is decorative: a failed hydration must not break the page.
      if (generation !== contextGeneration) return
      set({ loading: false })
    }
  },

  reset: () => {
    contextGeneration += 1
    set({ context: null, loading: false })
  },
}))
