import { useEffect } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

import { RequireAuth } from './components/RequireAuth'
import { Card } from './components/ui/Card'
import { TopNav } from './components/ui/TopNav'
import { useAuth } from './stores/auth'

function LabHome() {
  const user = useAuth((state) => state.user)
  if (!user) return null

  return (
    <section className="mx-auto flex w-full max-w-5xl flex-col gap-8 px-6 py-16">
      <div className="space-y-4">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-google-blue">
          Challenge lab
        </p>
        <h1 className="text-4xl font-semibold tracking-tight text-gray-900 sm:text-5xl">
          Welcome to the lab, {user.username}
        </h1>
        <p className="max-w-2xl text-lg leading-relaxed text-gray-600">
          Web exploitation challenges land in later phases. Your session was
          verified locally by the lab with the shared JWT secret.
        </p>
      </div>

      <Card className="p-6 sm:p-8">
        <div className="flex flex-col gap-3">
          <div className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full bg-google-green" aria-hidden="true" />
            <h2 className="text-base font-semibold text-gray-900">Authenticated</h2>
          </div>
          <p className="max-w-2xl text-sm leading-relaxed text-gray-600">
            This page is protected. The lab never queries the panel database; it
            only validates the signed <code className="rounded bg-gray-100 px-1.5 py-0.5 text-xs">gdg_ctf</code>{' '}
            cookie.
          </p>
        </div>
      </Card>
    </section>
  )
}

export default function App() {
  const fetchMe = useAuth((state) => state.fetchMe)

  useEffect(() => {
    void fetchMe()
  }, [fetchMe])

  return (
    <div className="flex min-h-screen flex-col bg-gray-50">
      <TopNav app="Lab" />
      <main className="flex-1">
        <Routes>
          <Route
            path="/"
            element={
              <RequireAuth>
                <LabHome />
              </RequireAuth>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <footer className="border-t border-gray-200 px-6 py-4 text-center text-xs text-gray-500">
        GDG Algiers · Internal CTF
      </footer>
    </div>
  )
}
