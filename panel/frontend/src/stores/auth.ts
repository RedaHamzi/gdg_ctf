import { create } from 'zustand'

import { ApiError, apiFetch, errorMessage } from '../lib/api'
import { useChallenges } from './challenges'
import { useLeaderboard } from './leaderboard'

/** Clear every user-scoped store so a new login never sees the previous user. */
function resetUserScopedStores() {
  useChallenges.getState().reset()
  useLeaderboard.getState().reset()
}

export interface User {
  id: number
  username: string
  email: string
}

interface AuthState {
  user: User | null
  loading: boolean
  error: string | null
  initialized: boolean
  fetchMe: () => Promise<void>
  signin: (identifier: string, password: string) => Promise<void>
  signup: (username: string, email: string, password: string) => Promise<void>
  signout: () => Promise<void>
  clear: () => void
  resetError: () => void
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
    // Runs once per app boot; StrictMode's double effect is harmless.
    if (get().initialized) return
    set({ initialized: true, loading: true })
    try {
      const data = await apiFetch<UserResponse>('/auth/me')
      set({ user: data.user, loading: false, error: null })
    } catch (error) {
      // 401 simply means "not signed in"; it is not a UI error.
      const expected = error instanceof ApiError && error.status === 401
      if (get().user) {
        // A signin completed while this boot request was in flight; never
        // clobber the newer authenticated state.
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

  signin: async (identifier, password) => {
    resetUserScopedStores()
    set({ loading: true, error: null })
    try {
      const data = await apiFetch<UserResponse>('/auth/signin', {
        method: 'POST',
        body: JSON.stringify({ username_or_email: identifier, password }),
      })
      set({ user: data.user, loading: false, error: null })
    } catch (error) {
      set({ loading: false, error: errorMessage(error) })
      throw error
    }
  },

  signup: async (username, email, password) => {
    resetUserScopedStores()
    set({ loading: true, error: null })
    try {
      const data = await apiFetch<UserResponse>('/auth/signup', {
        method: 'POST',
        body: JSON.stringify({ username, email, password }),
      })
      set({ user: data.user, loading: false, error: null })
    } catch (error) {
      set({ loading: false, error: errorMessage(error) })
      throw error
    }
  },

  signout: async () => {
    try {
      await apiFetch<void>('/auth/signout', { method: 'POST' })
    } finally {
      // Local state is cleared even if the network call failed.
      resetUserScopedStores()
      set({ user: null, loading: false, error: null })
    }
  },

  clear: () => {
    resetUserScopedStores()
    set({ user: null, loading: false, error: null })
  },

  resetError: () => set({ error: null }),
}))

/** Backwards-compatible alias from the Phase 0 scaffold. */
export const useAuthStore = useAuth
