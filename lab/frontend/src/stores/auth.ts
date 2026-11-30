import { create } from 'zustand'

import { ApiError, apiFetch, errorMessage } from '../lib/api'

export interface User {
  id: number
  username: string
}

interface AuthState {
  user: User | null
  loading: boolean
  error: string | null
  initialized: boolean
  fetchMe: () => Promise<void>
  clear: () => void
}

interface UserResponse {
  user: User
}

export const useAuth = create<AuthState>((set, get) => ({
  user: null,
  loading: true,
  error: null,
  initialized: false,

  fetchMe: async () => {
    if (get().initialized) return
    set({ initialized: true, loading: true })
    try {
      // Stateless: the lab verifies the panel-issued JWT itself.
      const data = await apiFetch<UserResponse>('/auth/me')
      set({ user: data.user, loading: false, error: null })
    } catch (error) {
      const expected = error instanceof ApiError && error.status === 401
      if (get().user) {
        set({ loading: false })
        return
      }
      set({
        user: null,
        loading: false,
        error: expected ? null : errorMessage(error),
      })
    }
  },

  clear: () => set({ user: null, loading: false, error: null }),
}))

/** Backwards-compatible alias from the Phase 0 scaffold. */
export const useAuthStore = useAuth
