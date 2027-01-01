import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'

import type { Dataset, Doc, PlatformInfo, Stats, Video } from '../data'
import { usePersistentState } from './storage'

/*
  One context for everything: the dataset loaded from /data.json (with real
  loading and error states) and the things the user changes, persisted to
  localStorage under "shortextract:*".
*/

export type Note = { id: string; date: string; text: string }
export type Prefs = { autoplay: boolean; transcriptScale: number; platform: string; contentLang: string }

const DEFAULT_PREFS: Prefs = { autoplay: true, transcriptScale: 15, platform: 'all', contentLang: '' }
const EMPTY_STATS: Stats = { videos: 0, platforms: 0, duration_s: 0, frames: 0, analyzed: 0, views: 0 }

type Store = {
  loading: boolean
  error: string | null
  reload: () => void
  generated: string
  videos: Video[]
  platforms: PlatformInfo[]
  docs: Doc[]
  stats: Stats
  byId: (id: string) => Video | undefined
  prefs: Prefs
  setPrefs: (patch: Partial<Prefs>) => void
  resetPrefs: () => void
  notes: Record<string, Note[]>
  addNote: (id: string, text: string) => void
  removeNote: (id: string, noteId: string) => void
  checks: Record<string, string[]>
  toggleCheck: (id: string, step: string) => void
  resetChecks: (id: string) => void
  watched: Record<string, boolean>
  toggleWatched: (id: string) => void
  columns: string[] | null
  setColumns: (cols: string[] | null) => void
  languages: string[]
  diskSync: 'unknown' | 'saved' | 'off'
  clearLocal: () => void
}

const Ctx = createContext<Store | null>(null)

export function useStore(): Store {
  const s = useContext(Ctx)
  if (!s) throw new Error('useStore outside <StoreProvider>')
  return s
}

export function StoreProvider({ children }: { children: ReactNode }) {
  const [data, setData] = useState<Dataset | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let stale = false
    setLoading(true)
    setError(null)
    fetch('/data.json', { cache: 'no-store' })
      .then(async (r) => {
        if (!r.ok) throw new Error(`El servidor respondió ${r.status} al pedir /data.json.`)
        return (await r.json()) as Dataset
      })
      .then((d) => {
        if (stale) return
        setData(d)
        setLoading(false)
      })
      .catch((e: Error) => {
        if (stale) return
        setError(
          e.message === 'Failed to fetch'
            ? 'No se pudo cargar /data.json. Ejecuta dashboard/build.py y sirve la app con dashboard/serve.py.'
            : e.message,
        )
        setLoading(false)
      })
    return () => {
      stale = true
    }
  }, [attempt])

  const [prefs, setPrefsState] = usePersistentState<Prefs>('prefs', DEFAULT_PREFS)
  const [notes, setNotes] = usePersistentState<Record<string, Note[]>>('notes', {})
  const [checks, setChecks] = usePersistentState<Record<string, string[]>>('checks', {})
  const [watched, setWatched] = usePersistentState<Record<string, boolean>>('watched', {})
  const [columns, setColumns] = usePersistentState<string[] | null>('columns', null)
  const [hydrated, setHydrated] = useState(false)
  const [diskSync, setDiskSync] = useState<'unknown' | 'saved' | 'off'>('unknown')

  // Load state saved on disk by dashboard/serve.py (dashboard/data/state.json).
  // When the file has content it wins over localStorage; if the file does not
  // exist yet, the current localStorage values are written to disk below.
  useEffect(() => {
    let stale = false
    fetch('/api/state', { cache: 'no-store' })
      .then(async (r) => (r.ok ? ((await r.json()) as Record<string, unknown>) : null))
      .then((s) => {
        if (stale) return
        if (s && typeof s === 'object') {
          const hasState = ['prefs', 'notes', 'checks', 'watched', 'columns'].some((k) => s[k] !== undefined && s[k] !== null)
          if (hasState) {
            if (s.prefs && typeof s.prefs === 'object') setPrefsState((p) => ({ ...p, ...(s.prefs as Partial<Prefs>) }))
            if (s.notes && typeof s.notes === 'object') setNotes(s.notes as Record<string, Note[]>)
            if (s.checks && typeof s.checks === 'object') setChecks(s.checks as Record<string, string[]>)
            if (s.watched && typeof s.watched === 'object') setWatched(s.watched as Record<string, boolean>)
            if (s.columns !== undefined) setColumns((s.columns as string[] | null) ?? null)
          }
        }
        setHydrated(true)
      })
      .catch(() => {
        if (!stale) setHydrated(true)
      })
    return () => {
      stale = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Save every change to disk (debounced). localStorage stays as a fallback.
  useEffect(() => {
    if (!hydrated) return
    const timer = window.setTimeout(() => {
      fetch('/api/state', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prefs, notes, checks, watched, columns }),
      })
        .then((r) => setDiskSync(r.ok ? 'saved' : 'off'))
        .catch(() => setDiskSync('off'))
    }, 250)
    return () => window.clearTimeout(timer)
  }, [hydrated, prefs, notes, checks, watched, columns])

  const videos = useMemo(() => data?.videos ?? [], [data])
  const index = useMemo(() => new Map(videos.map((v) => [v.id, v])), [videos])
  const languages = useMemo(() => {
    const set = new Set<string>()
    for (const v of videos) for (const code of Object.keys(v.translations ?? {})) set.add(code)
    return [...set].sort()
  }, [videos])

  const addNote = useCallback(
    (id: string, text: string) => {
      const note: Note = { id: `${id}-${Date.now()}`, date: new Date().toISOString().slice(0, 10), text }
      setNotes((n) => ({ ...n, [id]: [note, ...(n[id] ?? [])] }))
    },
    [setNotes],
  )

  const store: Store = {
    loading,
    error,
    reload: () => setAttempt((n) => n + 1),
    generated: data?.generated ?? '',
    videos,
    platforms: data?.platforms ?? [],
    docs: data?.docs ?? [],
    stats: data?.stats ?? EMPTY_STATS,
    byId: (id) => index.get(id),
    prefs,
    setPrefs: (patch) => setPrefsState((p) => ({ ...p, ...patch })),
    resetPrefs: () => setPrefsState(DEFAULT_PREFS),
    notes,
    addNote,
    removeNote: (id, noteId) => setNotes((n) => ({ ...n, [id]: (n[id] ?? []).filter((x) => x.id !== noteId) })),
    checks,
    toggleCheck: (id, step) =>
      setChecks((c) => {
        const cur = c[id] ?? []
        return { ...c, [id]: cur.includes(step) ? cur.filter((x) => x !== step) : [...cur, step] }
      }),
    resetChecks: (id) =>
      setChecks((c) => {
        const next = { ...c }
        delete next[id]
        return next
      }),
    watched,
    toggleWatched: (id) => setWatched((w) => ({ ...w, [id]: !w[id] })),
    columns,
    setColumns,
    languages,
    diskSync,
    clearLocal: () => {
      setNotes({})
      setChecks({})
      setWatched({})
      setColumns(null)
    },
  }

  return <Ctx.Provider value={store}>{children}</Ctx.Provider>
}
