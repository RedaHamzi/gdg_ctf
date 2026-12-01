import { create } from 'zustand'

import { apiFetch, errorMessage } from '../lib/api'

export type ReportStatus =
  | 'pending'
  | 'in_progress'
  | 'ok'
  | 'error'
  | 'timeout'

export interface ReportVisit {
  id: number
  post_id: number
  status: ReportStatus
  created_at: string
  finished_at: string | null
}

interface SubmitResponse {
  visit: { id: number; status: string }
}

interface MineResponse {
  visits: ReportVisit[]
}

interface ReportsState {
  visits: ReportVisit[]
  loading: boolean
  submitting: boolean
  error: string | null
  submit: (postId: number, url: string) => Promise<{ id: number; status: string }>
  fetchMine: () => Promise<void>
  reset: () => void
}

let reportsGeneration = 0

export const useReports = create<ReportsState>((set) => ({
  visits: [],
  loading: false,
  submitting: false,
  error: null,

  submit: async (postId, url) => {
    set({ submitting: true, error: null })
    try {
      const data = await apiFetch<SubmitResponse>('/reports/submit', {
        method: 'POST',
        body: JSON.stringify({ post_id: postId, url }),
      })
      set({ submitting: false })
      return data.visit
    } catch (error) {
      set({ submitting: false, error: errorMessage(error) })
      throw error
    }
  },

  fetchMine: async () => {
    const generation = reportsGeneration
    set({ loading: true, error: null })
    try {
      const data = await apiFetch<MineResponse>('/reports/mine')
      if (generation !== reportsGeneration) return
      set({ visits: data.visits, loading: false })
    } catch (error) {
      if (generation !== reportsGeneration) return
      set({ loading: false, error: errorMessage(error) })
    }
  },

  reset: () => {
    reportsGeneration += 1
    set({ visits: [], loading: false, submitting: false, error: null })
  },
}))
