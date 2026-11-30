import { useEffect } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

import { RequireAuth } from './components/RequireAuth'
import { TopNav } from './components/ui/TopNav'
import Dashboard from './pages/Dashboard'
import Leaderboard from './pages/Leaderboard'
import SignIn from './pages/SignIn'
import SignUp from './pages/SignUp'
import Submit from './pages/Submit'
import { useAuth } from './stores/auth'

export default function App() {
  const fetchMe = useAuth((state) => state.fetchMe)

  useEffect(() => {
    void fetchMe()
  }, [fetchMe])

  return (
    <div className="flex min-h-screen flex-col bg-gray-50">
      <TopNav app="Panel" />
      <main className="flex-1">
        <Routes>
          <Route path="/signin" element={<SignIn />} />
          <Route path="/signup" element={<SignUp />} />
          <Route
            path="/"
            element={
              <RequireAuth>
                <Dashboard />
              </RequireAuth>
            }
          />
          <Route
            path="/submit"
            element={
              <RequireAuth>
                <Submit />
              </RequireAuth>
            }
          />
          <Route
            path="/leaderboard"
            element={
              <RequireAuth>
                <Leaderboard />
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
