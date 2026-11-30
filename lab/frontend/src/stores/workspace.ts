import { create } from 'zustand'

import { apiFetch, errorMessage } from '../lib/api'

interface WorkspaceResponse {
  workspace: { trace: string }
}

interface WorkspaceState {
  trace: string | null
  loading: boolean
  error: string | null
  checked: boolean
  check: () => Promise<void>
  reset: () => void
}

interface PageConfig {
  trace?: { value?: string }
}

let workspaceGeneration = 0

export const useWorkspace = create<WorkspaceState>((set, get) => ({
  trace: null,
  loading: false,
  error: null,
  checked: false,

  check: async () => {
    if (get().checked) return
    const config = (window as Window & { appConfig?: PageConfig }).appConfig
    if (!config || !config.trace || config.trace.value !== 'on') return

    set({ checked: true, loading: true, error: null })
    const generation = ++workspaceGeneration
    try {
      const data = await apiFetch<WorkspaceResponse>('/lab/workspace')
      if (generation !== workspaceGeneration) return
      set({ trace: data.workspace.trace, loading: false })
    } catch (error) {
      if (generation !== workspaceGeneration) return
      set({ loading: false, error: errorMessage(error) })
    }
  },

  reset: () => {
    workspaceGeneration += 1
    set({ trace: null, loading: false, error: null, checked: false })
  },
}))
