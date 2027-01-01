import { useEffect, useMemo, useRef, useState } from 'react'

import { Link } from '../components/Link'
import { EmptyState } from '../components/EmptyState'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { pillClass } from '../components/Pill'
import { TextInput } from '../components/Field'
import type { SearchHit } from '../data'
import { navigate } from '../lib/router'

const SUGGESTIONS = ['HyperFrames', 'MrBeast', 'Whisper', 'transcripción']

function escapeRe(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

function Highlight({ text, q }: { text: string; q: string }) {
  const parts = useMemo(() => {
    const tokens = q.trim().split(/\s+/).filter(Boolean).map(escapeRe)
    if (!tokens.length) return [text]
    const re = new RegExp(`(${tokens.join('|')})`, 'gi')
    return text.split(re)
  }, [text, q])
  return (
    <>
      {parts.map((part, i) =>
        i % 2 === 1 ? (
          <mark key={i} className="rounded-[2px] bg-risk/20 px-0.5 text-fg">
            {part}
          </mark>
        ) : (
          <span key={i}>{part}</span>
        ),
      )}
    </>
  )
}

function initialQ(): string {
  return new URLSearchParams(window.location.search).get('q') ?? ''
}

export function Search() {
  const [q, setQ] = useState(initialQ)
  const [results, setResults] = useState<SearchHit[] | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    inputRef.current?.focus()
  }, [])

  // Keep the URL in sync so searches can be shared/bookmarked.
  useEffect(() => {
    const term = q.trim()
    window.history.replaceState(null, '', term ? `/buscar?q=${encodeURIComponent(term)}` : '/buscar')
  }, [q])

  useEffect(() => {
    const term = q.trim()
    if (term.length < 2) {
      setResults(null)
      setError(null)
      setLoading(false)
      return
    }
    let cancelled = false
    setLoading(true)
    setError(null)
    const t = window.setTimeout(async () => {
      try {
        const res = await fetch(`/api/search?q=${encodeURIComponent(term.slice(0, 120))}`, { cache: 'no-store' })
        const data = await res.json().catch(() => ({}))
        if (!res.ok || !data.ok) throw new Error(data.error || `El servidor respondió ${res.status}`)
        if (!cancelled) setResults(data.results as SearchHit[])
      } catch (err) {
        if (!cancelled) {
          setResults(null)
          setError(err instanceof Error ? err.message : 'No se pudo buscar')
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }, 250)
    return () => {
      cancelled = true
      window.clearTimeout(t)
    }
  }, [q])

  const term = q.trim()

  return (
    <>
      <PageHeader
        eyebrow="Archivo completo"
        title="Buscar"
        lede="Busca en títulos, resúmenes, estudios, transcripciones y subtítulos de todos los videos. Sin distinguir mayúsculas ni tildes."
      />

      <div className="mt-8 max-w-[680px] animate-rise [animation-delay:80ms]">
        <TextInput
          ref={inputRef}
          id="global-search"
          label="Buscar en todo el archivo"
          hideLabel
          search
          type="search"
          placeholder="Buscar en títulos, estudios, transcripciones…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        {term.length < 2 && (
          <div className="mt-4 flex flex-wrap items-center gap-2 text-[13px] text-muted">
            <span>Prueba:</span>
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setQ(s)}
                className="cursor-pointer rounded-full border border-line px-3 py-1 text-[12px] text-fg transition-colors hover:border-fg/40"
              >
                {s}
              </button>
            ))}
          </div>
        )}
        <div className="mt-2 flex min-h-6 items-center gap-4 text-[12.5px] text-muted" aria-live="polite">
          {loading && <span>Buscando…</span>}
          {!loading && results && (
            <>
              <span>
                {results.length} {results.length === 1 ? 'video' : 'videos'} para «{term}»
              </span>
              <button
                type="button"
                onClick={() => navigate(`/videos?q=${encodeURIComponent(term)}`)}
                className="cursor-pointer underline decoration-line underline-offset-2 hover:text-fg"
              >
                Filtrar en Videos
              </button>
            </>
          )}
        </div>
      </div>

      <div className="mt-6 max-w-[820px] space-y-5 animate-rise [animation-delay:140ms]">
        {error && (
          <div role="alert" className="rounded-[4px] border border-risk/60 bg-risk/[0.06] px-4 py-3 text-[13.5px] leading-relaxed text-fg">
            {error}
          </div>
        )}
        {!error && results && results.length === 0 && (
          <EmptyState title={`Sin resultados para «${term}»`}>Prueba con una palabra más corta o con sinónimos.</EmptyState>
        )}
        {results?.map((r) => (
          <Panel key={r.id} title={<Link to={`/videos/${r.id}`} className="underline decoration-line underline-offset-2 hover:decoration-fg">{r.title}</Link>} meta={`${r.platform} · ${r.uploader}`}>
            <ul className="mt-3 space-y-2 border-t border-line pt-3">
              {r.fields.map((f) => (
                <li key={f.name} className="grid gap-1 sm:grid-cols-[110px_1fr] sm:gap-3">
                  <span className="caps text-[10px] tracking-[0.16em] text-muted">{f.name}</span>
                  <span className="text-[13.5px] leading-relaxed text-muted">
                    <Highlight text={f.match} q={term} />
                  </span>
                </li>
              ))}
            </ul>
            <div className="mt-3">
              <Link to={`/videos/${r.id}`} className={pillClass('outline', 'sm')}>
                Ver ficha
              </Link>
            </div>
          </Panel>
        ))}
      </div>
    </>
  )
}
