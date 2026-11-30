import { Route, Routes } from 'react-router-dom'

import { Card } from './components/ui/Card'
import { TopNav } from './components/ui/TopNav'

function PanelHome() {
  return (
    <section className="mx-auto flex w-full max-w-5xl flex-col gap-8 px-6 py-16">
      <div className="space-y-4">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-google-blue">
          Phase 0 · Scaffold
        </p>
        <h1 className="text-4xl font-semibold tracking-tight text-gray-900 sm:text-5xl">
          GDG Algiers CTF — Panel
        </h1>
        <p className="max-w-2xl text-lg leading-relaxed text-gray-600">
          Participant-facing console for the GDG Algiers internal CTF. Challenges,
          scoring, and authentication arrive in later phases.
        </p>
      </div>

      <Card className="p-6 sm:p-8">
        <div className="flex flex-col gap-3">
          <div className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full bg-google-green" aria-hidden="true" />
            <h2 className="text-base font-semibold text-gray-900">Platform shell is online</h2>
          </div>
          <p className="max-w-2xl text-sm leading-relaxed text-gray-600">
            Caddy terminates the public origin; this panel owns <code className="rounded bg-gray-100 px-1.5 py-0.5 text-xs">/</code>{' '}
            and the lab owns <code className="rounded bg-gray-100 px-1.5 py-0.5 text-xs">/lab/</code>.
          </p>
        </div>
      </Card>
    </section>
  )
}

export default function App() {
  return (
    <div className="flex min-h-screen flex-col bg-gray-50">
      <TopNav app="Panel" />
      <main className="flex-1">
        <Routes>
          <Route path="/" element={<PanelHome />} />
        </Routes>
      </main>
      <footer className="border-t border-gray-200 px-6 py-4 text-center text-xs text-gray-500">
        GDG Algiers · Internal CTF
      </footer>
    </div>
  )
}
