import { useEffect, useRef, useState, type FormEvent } from 'react'

import { ApiError, errorMessage } from '../lib/api'
import { cn } from '../lib/cn'
import type { Challenge, SubmitResult } from '../stores/challenges'
import { Button } from './ui/Button'
import { Card } from './ui/Card'
import { Input } from './ui/Input'

const categoryStyles: Record<Challenge['category'], string> = {
  easy: 'bg-google-green text-white',
  medium: 'bg-google-yellow text-gray-900',
  hard: 'bg-google-red text-white',
}

type ResultState =
  | { kind: 'correct'; points: number }
  | { kind: 'incorrect' }
  | { kind: 'already' }
  | { kind: 'error'; message: string }

interface ChallengeCardProps {
  challenge: Challenge
  onSubmit: (slug: string, flag: string) => Promise<SubmitResult>
}

export function ChallengeCard({ challenge, onSubmit }: ChallengeCardProps) {
  const [expanded, setExpanded] = useState(false)
  const [hintVisible, setHintVisible] = useState(false)
  const [flag, setFlag] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [result, setResult] = useState<ResultState | null>(null)
  const collapseTimer = useRef<number | null>(null)

  useEffect(() => {
    return () => {
      if (collapseTimer.current !== null) {
        window.clearTimeout(collapseTimer.current)
      }
    }
  }, [])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const submitted = flag.trim()
    if (!submitted || submitting) return

    setSubmitting(true)
    setResult(null)
    try {
      const response = await onSubmit(challenge.slug, submitted)
      if (response.correct) {
        if (response.already_solved) {
          setResult({ kind: 'already' })
        } else {
          setResult({ kind: 'correct', points: response.points_earned ?? challenge.points })
          setFlag('')
          collapseTimer.current = window.setTimeout(() => setExpanded(false), 2000)
        }
      } else {
        setResult({ kind: 'incorrect' })
      }
    } catch (error) {
      const message =
        error instanceof ApiError && error.status === 429
          ? 'Too many attempts. Try again in a minute.'
          : errorMessage(error)
      setResult({ kind: 'error', message })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Card className={cn('overflow-hidden transition-opacity', challenge.solved && 'opacity-90')}>
      <button
        type="button"
        onClick={() => setExpanded((value) => !value)}
        className="flex w-full items-center justify-between gap-4 p-5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-google-blue/40"
        aria-expanded={expanded}
      >
        <div className="flex min-w-0 items-center gap-3">
          <span
            className={cn(
              'rounded-full px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wider',
              categoryStyles[challenge.category],
            )}
          >
            {challenge.category}
          </span>
          <div className="min-w-0">
            <h2 className="truncate text-base font-semibold text-gray-900">{challenge.title}</h2>
            <p
              className={cn(
                'text-sm',
                challenge.solved ? 'text-gray-400' : 'text-gray-500',
              )}
            >
              {challenge.points} points
            </p>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-3">
          {challenge.solved && (
            <span className="hidden items-center gap-1 text-sm font-medium text-google-green sm:inline-flex">
              <span aria-hidden="true">✓</span> Solved
            </span>
          )}
          <span className="text-lg text-gray-400" aria-hidden="true">
            {expanded ? '−' : '+'}
          </span>
        </div>
      </button>

      {expanded && (
        <div className="space-y-4 border-t border-gray-100 px-5 pb-5 pt-4">
          <p className="text-sm leading-relaxed text-gray-600">{challenge.description}</p>

          <div className="rounded-xl bg-gray-50 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-gray-500">
              What you should know
            </h3>
            <p className="mt-1.5 text-sm leading-relaxed text-gray-600">
              {challenge.what_to_know}
            </p>
          </div>

          {challenge.hint &&
            (hintVisible ? (
              <p className="rounded-xl border border-google-blue/20 bg-google-blue/5 p-3 text-sm leading-relaxed text-gray-700">
                <span className="font-semibold text-google-blue">Hint: </span>
                {challenge.hint}
              </p>
            ) : (
              <Button variant="ghost" size="sm" onClick={() => setHintVisible(true)}>
                Show hint
              </Button>
            ))}

          {challenge.solved ? (
            <div className="rounded-lg bg-google-green/10 px-4 py-3 text-sm font-medium text-google-green">
              Solved — nice work!
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="flex flex-col gap-3 sm:flex-row">
              <Input
                value={flag}
                onChange={(event) => setFlag(event.target.value)}
                placeholder="GdgAlgiers{...}"
                maxLength={200}
                disabled={submitting}
                aria-label={`Flag for ${challenge.title}`}
                className="sm:flex-1"
              />
              <Button type="submit" disabled={submitting || !flag.trim()}>
                {submitting ? 'Checking…' : 'Submit'}
              </Button>
            </form>
          )}

          {result && (
            <p
              className={cn(
                'rounded-lg px-4 py-2.5 text-sm font-medium',
                result.kind === 'correct' && 'bg-google-green/10 text-google-green',
                result.kind === 'incorrect' && 'bg-google-red/10 text-google-red',
                result.kind === 'already' && 'bg-gray-100 text-gray-600',
                result.kind === 'error' && 'bg-google-red/10 text-google-red',
              )}
            >
              {result.kind === 'correct' && `Correct! +${result.points} points`}
              {result.kind === 'incorrect' && 'Incorrect'}
              {result.kind === 'already' && 'Already solved'}
              {result.kind === 'error' && result.message}
            </p>
          )}
        </div>
      )}
    </Card>
  )
}
