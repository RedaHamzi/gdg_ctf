import { create } from 'zustand'

import { apiFetch, errorMessage } from '../lib/api'

export interface CdnLogEntry {
  id: number
  data_preview: string
  requester_user_id: number | null
  created_at: string
}

interface LogsResponse {
  logs: CdnLogEntry[]
}

interface CdnLogsState {
  logs: CdnLogEntry[]
  loading: boolean
  error: string | null
  fetch: () => Promise<void>
  reset: () => void
}

let logsGeneration = 0

export const useCdnLogs = create<CdnLogsState>((set) => ({
  logs: [],
  loading: false,
  error: null,

  fetch: async () => {
    const generation = logsGeneration
    set({ loading: true, error: null })
    try {
      const data = await apiFetch<LogsResponse>('/logs')
      if (generation !== logsGeneration) return
      set({ logs: data.logs, loading: false })
    } catch (error) {
      if (generation !== logsGeneration) return
      set({ loading: false, error: errorMessage(error) })
    }
  },

  reset: () => {
    logsGeneration += 1
    set({ logs: [], loading: false, error: null })
  },
}))
