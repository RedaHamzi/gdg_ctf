import { useEffect } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'

import { RequireAuth } from './components/RequireAuth'
import { TopNav } from './components/ui/TopNav'
import { initAnalytics } from './lib/analytics'
import Feed from './pages/Feed'
import Logs from './pages/Logs'
import PostDetail from './pages/PostDetail'
import Profile from './pages/Profile'
import Reports from './pages/Reports'
import { useAuth } from './stores/auth'

export default function App() {
  const fetchMe = useAuth((state) => state.fetchMe)
  const revalidate = useAuth((state) => state.revalidate)
  const location = useLocation()

  useEffect(() => {
    void fetchMe()
  }, [fetchMe])

  useEffect(() => {
    initAnalytics()
  }, [location.search])

  // The panel owns authentication. When a background tab wakes up, confirm the
  // shared session is still valid and clear user-scoped state if it is not.
  useEffect(() => {
    function checkSession() {
      if (document.visibilityState === 'visible') void revalidate()
    }
    document.addEventListener('visibilitychange', checkSession)
    window.addEventListener('focus', checkSession)
    return () => {
      document.removeEventListener('visibilitychange', checkSession)
      window.removeEventListener('focus', checkSession)
    }
  }, [revalidate])

  return (
    <div className="flex min-h-screen flex-col bg-gray-50">
      <TopNav app="Lab" />
      <main className="flex-1">
        <Routes>
          <Route
            path="/"
            element={
              <RequireAuth>
                <Feed />
              </RequireAuth>
            }
          />
          <Route
            path="/posts/:id"
            element={
              <RequireAuth>
                <PostDetail />
              </RequireAuth>
            }
          />
          <Route
            path="/profile"
            element={
              <RequireAuth>
                <Profile />
              </RequireAuth>
            }
          />
          <Route
            path="/profile/:username"
            element={
              <RequireAuth>
                <Profile />
              </RequireAuth>
            }
          />
          <Route
            path="/logs"
            element={
              <RequireAuth>
                <Logs />
              </RequireAuth>
            }
          />
          <Route
            path="/reports"
            element={
              <RequireAuth>
                <Reports />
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
