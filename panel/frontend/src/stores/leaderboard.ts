import { create } from 'zustand'

import { apiFetch, errorMessage } from '../lib/api'

export interface LeaderboardEntry {
  rank: number
  username: string
  total_score: number
  solved_count: number
}

interface LeaderboardState {
  entries: LeaderboardEntry[]
  updatedAt: string | null
  loading: boolean
  error: string | null
  fetch: () => Promise<void>
  reset: () => void
}

const initialState = {
  entries: [] as LeaderboardEntry[],
  updatedAt: null as string | null,
  loading: false,
  error: null as string | null,
}

export const useLeaderboard = create<LeaderboardState>((set) => ({
  ...initialState,

  fetch: async () => {
    set({ loading: true, error: null })
    try {
      const data = await apiFetch<{ entries: LeaderboardEntry[]; updated_at: string }>(
        '/leaderboard',
      )
      set({
        entries: data.entries,
        updatedAt: data.updated_at,
        loading: false,
        error: null,
      })
    } catch (error) {
      set({ loading: false, error: errorMessage(error) })
    }
  },

  reset: () => set({ ...initialState }),
}))
