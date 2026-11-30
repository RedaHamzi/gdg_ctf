import { useEffect, useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'

import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Input } from '../components/ui/Input'
import {
  hasErrors,
  validateSignup,
  type FieldErrors,
} from '../lib/validation'
import { useAuth } from '../stores/auth'

export default function SignUp() {
  const user = useAuth((state) => state.user)
  const loading = useAuth((state) => state.loading)
  const storeError = useAuth((state) => state.error)
  const signup = useAuth((state) => state.signup)
  const resetError = useAuth((state) => state.resetError)
  const navigate = useNavigate()

  const [username, setUsername] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    resetError()
  }, [resetError])

  if (user) {
    return <Navigate to="/" replace />
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const errors = validateSignup({ username, email, password, confirm })
    setFieldErrors(errors)
    if (hasErrors(errors)) return

    setSubmitting(true)
    try {
      await signup(username.trim(), email.trim(), password)
      navigate('/', { replace: true })
    } catch {
      // The store exposes the server error (e.g. generic duplicate message).
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="mx-auto flex w-full max-w-md flex-col gap-6 px-6 py-16">
      <div className="space-y-2 text-center">
        <h1 className="text-3xl font-semibold tracking-tight text-gray-900">Create account</h1>
        <p className="text-sm text-gray-600">Join the GDG Algiers internal CTF.</p>
      </div>

      <Card className="p-6 sm:p-8">
        <form className="flex flex-col gap-4" onSubmit={handleSubmit} noValidate>
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium text-gray-700" htmlFor="username">
              Username
            </label>
            <Input
              id="username"
              name="username"
              autoComplete="username"
              value={username}
              invalid={Boolean(fieldErrors.username)}
              onChange={(event) => setUsername(event.target.value)}
            />
            {fieldErrors.username && (
              <p className="text-xs text-google-red">{fieldErrors.username}</p>
            )}
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium text-gray-700" htmlFor="email">
              Email
            </label>
            <Input
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              value={email}
              invalid={Boolean(fieldErrors.email)}
              onChange={(event) => setEmail(event.target.value)}
            />
            {fieldErrors.email && <p className="text-xs text-google-red">{fieldErrors.email}</p>}
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium text-gray-700" htmlFor="new-password">
              Password
            </label>
            <Input
              id="new-password"
              name="password"
              type="password"
              autoComplete="new-password"
              value={password}
              invalid={Boolean(fieldErrors.password)}
              onChange={(event) => setPassword(event.target.value)}
            />
            {fieldErrors.password ? (
              <p className="text-xs text-google-red">{fieldErrors.password}</p>
            ) : (
              <p className="text-xs text-gray-500">At least 8 characters (max 72 bytes).</p>
            )}
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium text-gray-700" htmlFor="confirm-password">
              Confirm password
            </label>
            <Input
              id="confirm-password"
              name="confirm_password"
              type="password"
              autoComplete="new-password"
              value={confirm}
              invalid={Boolean(fieldErrors.confirm)}
              onChange={(event) => setConfirm(event.target.value)}
            />
            {fieldErrors.confirm && (
              <p className="text-xs text-google-red">{fieldErrors.confirm}</p>
            )}
          </div>

          {storeError && (
            <p className="rounded-lg bg-google-red/10 px-3 py-2 text-sm text-google-red" role="alert">
              {storeError}
            </p>
          )}

          <Button type="submit" disabled={submitting || loading} className="mt-2">
            {submitting ? 'Creating account…' : 'Create account'}
          </Button>
        </form>

        <p className="mt-6 text-center text-sm text-gray-600">
          Already registered?{' '}
          <Link className="font-medium text-google-blue hover:underline" to="/signin">
            Sign in
          </Link>
        </p>
      </Card>
    </section>
  )
}
