import { create } from 'zustand'

import { ApiError, apiFetch, errorMessage } from '../lib/api'
import { bootstrapState, clearState } from '../lib/lab_state'
import { useCdnLogs } from './cdnLogs'
import { useExperimentalUploads } from './experimentalUploads'
import { usePostDetail } from './postDetail'
import { usePosts } from './posts'
import { useProfile } from './profile'
import { useProfileBio } from './profileBio'
import { useProfileContext } from './profileContext'
import { useReports } from './reports'
import { useWorkspace } from './workspace'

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
  revalidate: () => Promise<void>
  signout: () => void
  clear: () => void
}

interface UserResponse {
  user: User
}

let revalidating = false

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
      // Refresh the per-session client preference without blocking boot.
      void apiFetch<void>('/lab/init', { method: 'POST' }).catch(() => {})
      // Copy the short-lived editor preference before the cookie expires.
      void bootstrapState()
    } catch (error) {
      const expected = error instanceof ApiError && error.status === 401
      if (get().user) {
        set({ loading: false })
        return
      }
      // No session: discard any preference left behind by a previous account.
      if (expected) resetLabUserStores()
      set({
        user: null,
        loading: false,
        error: expected ? null : errorMessage(error),
      })
    }
  },

  // Re-check the shared session when a background tab becomes active again.
  // The panel is the auth authority, so its sign-out must clear this app too.
  revalidate: async () => {
    if (!get().initialized || revalidating) return
    revalidating = true
    try {
      const data = await apiFetch<UserResponse>('/auth/me')
      set({ user: data.user, loading: false, error: null })
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        resetLabUserStores()
        set({ user: null, loading: false, error: null })
      }
    } finally {
      revalidating = false
    }
  },

  // The panel owns authentication, so a lab sign-out cannot revoke the JWT.
  // It clears every user-scoped store and the local session view; the HttpOnly
  // cookie itself stays until the participant signs out on the panel.
  signout: () => {
    resetLabUserStores()
    set({ user: null, loading: false, error: null, initialized: false })
  },

  clear: () => set({ user: null, loading: false, error: null }),
}))

/** Clear every lab store that holds data belonging to the signed-in user. */
export function resetLabUserStores(): void {
  usePosts.getState().reset()
  usePostDetail.getState().reset()
  useProfile.getState().reset()
  useProfileBio.getState().reset()
  useProfileContext.getState().reset()
  useExperimentalUploads.getState().reset()
  useReports.getState().reset()
  useCdnLogs.getState().reset()
  useWorkspace.getState().reset()
  clearState()
}

/** Backwards-compatible alias from the Phase 0 scaffold. */
export const useAuthStore = useAuth
