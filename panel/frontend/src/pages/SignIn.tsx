import { useEffect, useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'

import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Input } from '../components/ui/Input'
import { useAuth } from '../stores/auth'

interface LocationState {
  from?: { pathname?: string }
}

export default function SignIn() {
  const user = useAuth((state) => state.user)
  const loading = useAuth((state) => state.loading)
  const storeError = useAuth((state) => state.error)
  const signin = useAuth((state) => state.signin)
  const resetError = useAuth((state) => state.resetError)

  const navigate = useNavigate()
  const location = useLocation()
  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    resetError()
  }, [resetError])

  if (user) {
    return <Navigate to="/" replace />
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    if (!identifier.trim() || !password) {
      setFormError('Enter your username/email and password.')
      return
    }
    setSubmitting(true)
    try {
      await signin(identifier, password)
      const from = (location.state as LocationState | null)?.from?.pathname
      navigate(from && from !== '/signin' ? from : '/', { replace: true })
    } catch {
      // The store already exposes a human-readable error.
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="mx-auto flex w-full max-w-md flex-col gap-6 px-6 py-16">
      <div className="space-y-2 text-center">
        <h1 className="text-3xl font-semibold tracking-tight text-gray-900">Sign in</h1>
        <p className="text-sm text-gray-600">Use your username or email address.</p>
      </div>

      <Card className="p-6 sm:p-8">
        <form className="flex flex-col gap-4" onSubmit={handleSubmit} noValidate>
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium text-gray-700" htmlFor="identifier">
              Username or email
            </label>
            <Input
              id="identifier"
              name="username_or_email"
              autoComplete="username"
              value={identifier}
              onChange={(event) => setIdentifier(event.target.value)}
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium text-gray-700" htmlFor="password">
              Password
            </label>
            <Input
              id="password"
              name="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </div>

          {(formError || storeError) && (
            <p className="rounded-lg bg-google-red/10 px-3 py-2 text-sm text-google-red" role="alert">
              {formError ?? storeError}
            </p>
          )}

          <Button type="submit" disabled={submitting || loading} className="mt-2">
            {submitting ? 'Signing in…' : 'Sign in'}
          </Button>
        </form>

        <p className="mt-6 text-center text-sm text-gray-600">
          New here?{' '}
          <Link className="font-medium text-google-blue hover:underline" to="/signup">
            Create an account
          </Link>
        </p>
      </Card>
    </section>
  )
}
