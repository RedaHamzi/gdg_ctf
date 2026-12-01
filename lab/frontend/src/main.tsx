import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'

import App from './App'
import { initRuntime } from './lib/analytics'
import './index.css'

// Vite exposes the configured base ("/" or "/lab/"). React Router expects a
// basename without a trailing slash (except for root).
const configuredBase = import.meta.env.BASE_URL
const basename = configuredBase === '/' ? '/' : configuredBase.replace(/\/$/, '')

initRuntime()

const rootElement = document.getElementById('root')
if (!rootElement) {
  throw new Error('Root element #root not found')
}

ReactDOM.createRoot(rootElement).render(
  <React.StrictMode>
    <BrowserRouter basename={basename}>
      <App />
    </BrowserRouter>
  </React.StrictMode>,
)
