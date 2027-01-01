import { useCallback, useEffect, useRef, useState } from 'react'

import { Footer } from './app/Footer'
import { Guide } from './app/Guide'
import { Header } from './app/Header'
import { MobileNav } from './app/MobileNav'
import { ShortcutsHelp } from './app/ShortcutsHelp'
import { TopNav } from './app/TopNav'
import { EmptyState } from './components/EmptyState'
import { Pill } from './components/Pill'
import { Skeleton } from './components/Skeleton'
import { ToastProvider, useToast } from './components/Toast'
import { copy } from './data'
import { useHotkeys } from './lib/hotkeys'
import { match, navigate, usePath, useRouteEffects, type Route } from './lib/router'
import { StoreProvider, useStore } from './lib/store'
import { useTheme } from './lib/theme'
import { Compare } from './pages/Compare'
import { NewAnalysis } from './pages/NewAnalysis'
import { NotFound } from './pages/NotFound'
import { Overview } from './pages/Overview'
import { Search } from './pages/Search'
import { Settings } from './pages/Settings'
import { VideoDetail } from './pages/VideoDetail'
import { Videos } from './pages/Videos'

function titleFor(route: Route, name?: string) {
  const page =
    route.name === 'overview'
      ? null
      : route.name === 'video'
        ? (name ?? 'Video')
        : route.name === 'not-found'
          ? 'No encontrado'
          : route.name === 'videos'
            ? 'Videos'
            : route.name === 'new'
              ? 'Nuevo'
              : route.name === 'search'
                ? 'Buscar'
                : route.name === 'compare'
                  ? 'Comparar'
                  : 'Ajustes'
  return page ? `${page} · ${copy.title}` : copy.title
}

function LoadingPage() {
  return (
    <div aria-busy="true" aria-label="Cargando datos" className="mt-8 space-y-4 animate-fade">
      <div className="grid grid-cols-2 gap-4 border-b border-line pb-6 sm:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="space-y-3">
            <Skeleton className="h-2.5 w-24" />
            <Skeleton className="h-9 w-20" />
            <Skeleton className="h-2.5 w-28" />
          </div>
        ))}
      </div>
      <div className="grid gap-5 pt-4 sm:grid-cols-2 lg:grid-cols-3">
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <Skeleton key={i} className="h-56 w-full" />
        ))}
      </div>
    </div>
  )
}

function Page({ route }: { route: Route }) {
  switch (route.name) {
    case 'overview':
      return <Overview />
    case 'videos':
      return <Videos />
    case 'video':
      return <VideoDetail id={route.id} />
    case 'new':
      return <NewAnalysis />
    case 'search':
      return <Search />
    case 'compare':
      return <Compare />
    case 'settings':
      return <Settings />
    default:
      return <NotFound />
  }
}

function Shell() {
  const { theme, toggle } = useTheme()
  const { stats, videos, byId, loading, error, reload } = useStore()
  const toast = useToast()
  const path = usePath()
  const route = match(path)
  const [guideOpen, setGuideOpen] = useState(false)
  const [helpOpen, setHelpOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  useRouteEffects(path, titleFor(route, route.name === 'video' ? byId(route.id)?.title : undefined))

  // Move focus to the new page's title after client-side navigation (not on first load).
  const first = useRef(true)
  useEffect(() => {
    if (first.current) {
      first.current = false
      return
    }
    const t = window.setTimeout(() => {
      const a = document.activeElement
      if (a && a !== document.body && a.closest('main') && a.matches('input,textarea,select')) return
      document.querySelector<HTMLElement>('[data-page-title]')?.focus({ preventScroll: true })
    }, 60)
    return () => window.clearTimeout(t)
  }, [path])

  useHotkeys({
    'g o': () => navigate('/'),
    'g v': () => navigate('/videos'),
    'g n': () => navigate('/nuevo'),
    'g b': () => navigate('/buscar'),
    'g c': () => navigate('/compare'),
    'g s': () => navigate('/settings'),
    '/': () => {
      if (match(window.location.pathname).name !== 'search') navigate('/buscar')
      window.setTimeout(() => document.getElementById('global-search')?.focus(), 160)
    },
    t: toggle,
    '?': () => setHelpOpen((o) => !o),
  })

  const closeGuide = useCallback(() => setGuideOpen(false), [])
  const closeHelp = useCallback(() => setHelpOpen(false), [])
  const closeMenu = useCallback(() => setMenuOpen(false), [])

  return (
    <div className="flex min-h-dvh flex-col bg-bg text-fg">
      <a
        href="#main"
        className="caps fixed top-3 left-3 z-[70] inline-flex min-h-10 -translate-y-16 items-center rounded-full bg-fg px-4 py-2.5 text-[11px] text-bg opacity-0 transition-[translate,opacity] focus-visible:pointer-events-auto focus-visible:translate-y-0 focus-visible:opacity-100"
      >
        Saltar al contenido
      </a>
      <div className="mx-auto w-full max-w-[1304px] px-4 pt-4 sm:px-8 sm:pt-5">
        <TopNav path={path} onOpenMenu={() => setMenuOpen(true)} onOpenShortcuts={() => setHelpOpen(true)} />
      </div>
      <main id="main" className="mx-auto w-full max-w-[1304px] flex-1 px-4 pt-7 pb-16 sm:px-8 sm:pt-[30px] sm:pb-24">
        <Header
          count={stats.videos}
          duration={stats.duration_s}
          analyzed={stats.analyzed}
          theme={theme}
          onToggleTheme={toggle}
          onOpenGuide={() => setGuideOpen(true)}
        />
        {loading ? (
          <LoadingPage />
        ) : error ? (
          <div className="mt-10 animate-rise border-y-2 border-rule">
            <EmptyState
              tone="error"
              title="No se pudieron cargar los datos"
              action={
                <Pill
                  variant="outline"
                  onClick={() => {
                    reload()
                    toast.show({ tone: 'info', title: 'Reintentando…' })
                  }}
                >
                  Reintentar
                </Pill>
              }
              className="py-16"
            >
              {error}
            </EmptyState>
          </div>
        ) : (
          <div className={route.name === 'overview' ? '' : 'mt-10 sm:mt-12'}>
            <Page route={route} />
          </div>
        )}
        {!loading && !error && videos.length === 0 && route.name !== 'videos' ? (
          <p className="caps mt-8 text-[10.5px] text-muted">Aún no hay videos en extracts/. Ejecuta extract.py con un enlace.</p>
        ) : null}
      </main>
      <Footer onOpenShortcuts={() => setHelpOpen(true)} onOpenGuide={() => setGuideOpen(true)} />

      <Guide open={guideOpen} onClose={closeGuide} />
      <ShortcutsHelp open={helpOpen} onClose={closeHelp} />
      <MobileNav open={menuOpen} onClose={closeMenu} path={path} />
    </div>
  )
}

export function App() {
  return (
    <ToastProvider>
      <StoreProvider>
        <Shell />
      </StoreProvider>
    </ToastProvider>
  )
}
