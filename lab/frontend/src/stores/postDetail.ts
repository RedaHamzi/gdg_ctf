import { create } from 'zustand'

import { apiFetch, errorMessage } from '../lib/api'

export interface PostDetail {
  id: number
  title: string
  body: string
  author_username: string
  created_at: string
}

export interface CommentItem {
  id: number
  author_username: string
  body: string
  created_at: string
}

interface PostDetailResponse {
  post: PostDetail
  comments: CommentItem[]
}

interface CommentResponse {
  comment: CommentItem
}

interface PostDetailState {
  post: PostDetail | null
  comments: CommentItem[]
  loading: boolean
  error: string | null
  fetch: (id: number) => Promise<void>
  addComment: (id: number, body: string) => Promise<CommentItem>
  reset: () => void
}

let detailGeneration = 0

export const usePostDetail = create<PostDetailState>((set, get) => ({
  post: null,
  comments: [],
  loading: false,
  error: null,

  fetch: async (id) => {
    const generation = ++detailGeneration
    set({ loading: true, error: null, post: null, comments: [] })
    try {
      const data = await apiFetch<PostDetailResponse>(`/posts/${id}`)
      if (generation !== detailGeneration) return
      set({ post: data.post, comments: data.comments, loading: false, error: null })
    } catch (error) {
      if (generation !== detailGeneration) return
      set({ loading: false, error: errorMessage(error) })
    }
  },

  addComment: async (id, body) => {
    try {
      const data = await apiFetch<CommentResponse>(`/posts/${id}/comments`, {
        method: 'POST',
        body: JSON.stringify({ body }),
      })
      // A slow comment response must not be appended to a different post the
      // participant has navigated to in the meantime.
      if (get().post?.id === id) {
        set((state) => ({ comments: [...state.comments, data.comment], error: null }))
      }
      return data.comment
    } catch (error) {
      set({ error: errorMessage(error) })
      throw error
    }
  },

  reset: () => {
    detailGeneration += 1
    set({ post: null, comments: [], loading: false, error: null })
  },
}))
