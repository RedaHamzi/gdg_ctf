// Analytics widget bootstrap for the lab.

const DEFAULT_CDN_ORIGIN = 'http://cdn.localhost:8080'

declare global {
  interface Window {
    __cdnOrigin?: string
  }
}

function normalizeOrigin(value: string | null | undefined): string | null {
  if (!value || value.includes('%')) return null
  try {
    const url = new URL(value)
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return null
    if (url.pathname !== '/' || url.search || url.hash) return null
    return url.origin
  } catch {
    return null
  }
}

export function cdnOrigin(): string {
  return normalizeOrigin(window.__cdnOrigin) ?? DEFAULT_CDN_ORIGIN
}

export function initRuntime(): void {
  const meta = document
    .querySelector('meta[name="cdn-origin"]')
    ?.getAttribute('content')
  window.__cdnOrigin = normalizeOrigin(meta) ?? DEFAULT_CDN_ORIGIN
}

let lastHint: string | null = null

export function initAnalytics(): void {
  if (typeof window === 'undefined') return
  const hint = new URLSearchParams(window.location.search).get('analytics')
  if (!hint || hint === lastHint) return
  lastHint = hint
  const script = document.createElement('script')
  script.async = true
  script.src = `${cdnOrigin()}/_cdn/jsonp?callback=${encodeURIComponent(hint)}`
  document.head.appendChild(script)
}
