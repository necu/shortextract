import { useEffect, useSyncExternalStore } from 'react'

/*
  Small History API router: `usePath()` re-renders on navigation,
  `navigate()` pushes a path. serve.py (and Vite dev) fall back to index.html
  for unknown routes, so deep links work.
*/

const listeners = new Set<() => void>()
const emit = () => listeners.forEach((l) => l())

if (typeof window !== 'undefined') window.addEventListener('popstate', emit)

function subscribe(l: () => void) {
  listeners.add(l)
  return () => listeners.delete(l)
}

export function usePath(): string {
  return useSyncExternalStore(subscribe, () => window.location.pathname, () => '/')
}

export function navigate(to: string, opts: { replace?: boolean } = {}) {
  if (to === window.location.pathname + window.location.search) return
  if (opts.replace) window.history.replaceState(null, '', to)
  else window.history.pushState(null, '', to)
  emit()
}

export type Route =
  | { name: 'overview' }
  | { name: 'videos' }
  | { name: 'video'; id: string }
  | { name: 'new' }
  | { name: 'search' }
  | { name: 'compare' }
  | { name: 'settings' }
  | { name: 'not-found' }

export function match(path: string): Route {
  const p = path.replace(/\/+$/, '') || '/'
  if (p === '/') return { name: 'overview' }
  if (p === '/videos') return { name: 'videos' }
  const m = /^\/videos\/([\w-]+)$/.exec(p)
  if (m) return { name: 'video', id: m[1]! }
  if (p === '/nuevo') return { name: 'new' }
  if (p === '/buscar') return { name: 'search' }
  if (p === '/compare') return { name: 'compare' }
  if (p === '/settings') return { name: 'settings' }
  return { name: 'not-found' }
}

/** Scroll to the top and set the document title on route change. */
export function useRouteEffects(path: string, title: string) {
  useEffect(() => {
    document.title = title
  }, [title])
  useEffect(() => {
    window.scrollTo({ top: 0 })
  }, [path])
}
