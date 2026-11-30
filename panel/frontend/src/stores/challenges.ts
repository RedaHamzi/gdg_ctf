import { create } from 'zustand'

import { apiFetch, errorMessage } from '../lib/api'

export type Category = 'easy' | 'medium' | 'hard'

export interface Challenge {
  slug: string
  title: string
  category: Category
  points: number
  description: string
  what_to_know: string
  hint: string | null
  solved: boolean
  solved_at: string | null
}

export interface CategoryProgress {
  solved: number
  total: number
}

export interface SolvedChallenge {
  slug: string
  points: number
  solved_at: string | null
}

export interface Progress {
  total_score: number
  solved_count: number
  rank: number
  per_category: Record<Category, CategoryProgress>
  solved: SolvedChallenge[]
  submissions_count: number
}

export interface SubmitResult {
  correct: boolean
  already_solved?: boolean
  points_earned?: number
  total_score?: number
  rank?: number
  reason?: string
}

interface ChallengesState {
  challenges: Challenge[]
  progress: Progress | null
  loading: boolean
  error: string | null
  fetchAll: () => Promise<void>
  submitFlag: (slug: string, flag: string) => Promise<SubmitResult>
  reset: () => void
}

const initialState = {
  challenges: [] as Challenge[],
  progress: null as Progress | null,
  loading: false,
  error: null as string | null,
}

export const useChallenges = create<ChallengesState>((set, get) => ({
  ...initialState,

  fetchAll: async () => {
    set({ loading: true, error: null })
    try {
      const [challengeData, progress] = await Promise.all([
        apiFetch<{ challenges: Challenge[] }>('/challenges'),
        apiFetch<Progress>('/me/progress'),
      ])
      set({
        challenges: challengeData.challenges,
        progress,
        loading: false,
        error: null,
      })
    } catch (error) {
      set({ loading: false, error: errorMessage(error) })
    }
  },

  submitFlag: async (slug, flag) => {
    const result = await apiFetch<SubmitResult>('/submit', {
      method: 'POST',
      body: JSON.stringify({ slug, flag }),
    })

    if (result.correct && !result.already_solved) {
      const solvedAt = new Date().toISOString()
      const current = get()
      const challenge = current.challenges.find((item) => item.slug === slug)
      set((state) => {
        const progress = state.progress
        let nextProgress = progress
        if (progress && challenge) {
          const category = challenge.category
          nextProgress = {
            ...progress,
            total_score: result.total_score ?? progress.total_score,
            rank: result.rank ?? progress.rank,
            solved_count: progress.solved_count + 1,
            per_category: {
              ...progress.per_category,
              [category]: {
                ...progress.per_category[category],
                solved: progress.per_category[category].solved + 1,
              },
            },
            solved: [
              ...progress.solved,
              {
                slug,
                points: result.points_earned ?? challenge.points,
                solved_at: solvedAt,
              },
            ],
          }
        }
        return {
          ...state,
          progress: nextProgress,
          challenges: state.challenges.map((item) =>
            item.slug === slug ? { ...item, solved: true, solved_at: solvedAt } : item,
          ),
        }
      })
    }

    return result
  },

  reset: () => set({ ...initialState }),
}))
