import { create } from 'zustand'

import { apiFetch, errorMessage } from '../lib/api'

export interface PostSummary {
  id: number
  title: string
  body_preview: string
  author_username: string
  created_at: string
  comment_count: number
}

export interface CreatedPost {
  id: number
  title: string
  body: string
  author_username: string
  created_at: string
}

interface FeedResponse {
  posts: PostSummary[]
  next_before: string | null
}

interface CreatePostResponse {
  post: CreatedPost
}

interface PostsState {
  posts: PostSummary[]
  loading: boolean
  error: string | null
  nextBefore: string | null
  fetch: () => Promise<void>
  fetchMore: () => Promise<void>
  create: (title: string, body: string) => Promise<CreatedPost>
  reset: () => void
}

// Bumped on reset so a response that lands after sign-out cannot repopulate the
// store with the previous user's data.
let feedGeneration = 0

export const usePosts = create<PostsState>((set, get) => ({
  posts: [],
  loading: false,
  error: null,
  nextBefore: null,

  fetch: async () => {
    const generation = ++feedGeneration
    set({ loading: true, error: null })
    try {
      const data = await apiFetch<FeedResponse>('/posts?limit=20')
      if (generation !== feedGeneration) return
      set({ posts: data.posts, nextBefore: data.next_before, loading: false, error: null })
    } catch (error) {
      if (generation !== feedGeneration) return
      set({ loading: false, error: errorMessage(error) })
    }
  },

  fetchMore: async () => {
    const before = get().nextBefore
    if (!before || get().loading) return
    const generation = feedGeneration
    set({ loading: true, error: null })
    try {
      const data = await apiFetch<FeedResponse>(
        `/posts?limit=20&before=${encodeURIComponent(before)}`,
      )
      if (generation !== feedGeneration) return
      set((state) => ({
        posts: [...state.posts, ...data.posts],
        nextBefore: data.next_before,
        loading: false,
        error: null,
      }))
    } catch (error) {
      if (generation !== feedGeneration) return
      set({ loading: false, error: errorMessage(error) })
    }
  },

  create: async (title, body) => {
    try {
      const data = await apiFetch<CreatePostResponse>('/posts', {
        method: 'POST',
        body: JSON.stringify({ title, body }),
      })
      const summary: PostSummary = {
        id: data.post.id,
        title: data.post.title,
        body_preview: data.post.body.slice(0, 200),
        author_username: data.post.author_username,
        created_at: data.post.created_at,
        comment_count: 0,
      }
      set((state) => ({ posts: [summary, ...state.posts], error: null }))
      return data.post
    } catch (error) {
      set({ error: errorMessage(error) })
      throw error
    }
  },

  reset: () => {
    feedGeneration += 1
    set({ posts: [], loading: false, error: null, nextBefore: null })
  },
}))
