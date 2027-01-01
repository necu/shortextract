import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from 'react'

import { ArrowLeft, Check, Copy, ExternalLink, Maximize2, RotateCcw, Trash2 } from 'lucide-react'

import { Checkbox, Select, TextArea, TextInput } from '../components/Field'
import { Kpi } from '../components/Kpi'
import { Link } from '../components/Link'
import { Overlay } from '../components/Overlay'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { Pill, pillClass } from '../components/Pill'
import { Progress } from '../components/Progress'
import { TextTabs } from '../components/TextTabs'
import { useToast, ToastProvider } from '../components/Toast'
import { CHECKLIST_STEPS, langLabel, platformColor, type Section, type SrtCue, type TranscriptSegment, type Video } from '../data'
import { cx } from '../lib/cx'
import { fmtCompact, fmtDate, fmtNumber, fmtPercent, fmtTime, srtToSeconds } from '../lib/format'
import { engagement, statusLabel } from '../lib/metrics'
import { useStore } from '../lib/store'
import { NotFound } from './NotFound'

type TabKey = 'estudio' | 'transcripcion' | 'subtitulos' | 'fotogramas' | 'datos'

const TAB_LABEL: Record<TabKey, string> = {
  estudio: 'Estudio',
  transcripcion: 'Transcripción',
  subtitulos: 'Subtítulos',
  fotogramas: 'Fotogramas',
  datos: 'Datos',
}

export function VideoDetail({ id }: { id: string }) {
  const { byId } = useStore()
  const v = byId(id)
  if (!v) return <NotFound title="No existe ese video" body={`No hay ningún video con el id “${id}” en data.json.`} />
  return (
    <ToastProvider>
      <Detail key={v.id} v={v} />
    </ToastProvider>
  )
}

function Detail({ v }: { v: Video }) {
  const { prefs, setPrefs, notes, addNote, removeNote, checks, toggleCheck, resetChecks, watched, toggleWatched } = useStore()
  const toast = useToast()
  const playerRef = useRef<HTMLVideoElement>(null)
  const [tab, setTab] = useState<TabKey>('estudio')
  const [lightbox, setLightbox] = useState<string | null>(null)
  const [draft, setDraft] = useState('')
  const [noteError, setNoteError] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const [activeT, setActiveT] = useState<number | null>(null)
  const [videoFailed, setVideoFailed] = useState(false)
  const initialT = useRef<number | null>(null)
  if (initialT.current === null) {
    const raw = new URLSearchParams(window.location.search).get('t')
    const parsed = raw === null || raw.trim() === '' ? NaN : Number(raw)
    initialT.current = Number.isFinite(parsed) ? parsed : NaN
  }
  const mine = notes[v.id] ?? []
  const doneSteps = checks[v.id] ?? []
  const isWatched = !!watched[v.id]

  const translations = v.translations ?? {}
  const trLangs = Object.keys(translations).sort()
  const lang = prefs.contentLang && translations[prefs.contentLang] ? prefs.contentLang : ''
  const tr = lang ? translations[lang] : null
  const sections = tr?.sections ?? v.sections
  const transcript = tr?.transcript ?? v.transcript
  const captions = tr?.captions ?? v.captions
  const shownSummary = tr?.summary ?? v.summary

  const tabs = useMemo<TabKey[]>(() => {
    const list: TabKey[] = ['estudio']
    if (v.transcript.length || v.translations) list.push('transcripcion')
    if (v.captions.cues.length || v.translations) list.push('subtitulos')
    if (v.frames.length || v.sheets.length) list.push('fotogramas')
    list.push('datos')
    return list
  }, [v])
  const currentTab: TabKey = tabs.includes(tab) ? tab : 'estudio'

  // Deep link /videos/<id>?t=<seconds>: place the playhead there once metadata is ready (no autoplay).
  useEffect(() => {
    const t = initialT.current
    if (!t || !Number.isFinite(t) || t <= 0) return
    const p = playerRef.current
    if (!p) return
    const apply = () => {
      const dur = Number.isFinite(p.duration) && p.duration > 0 ? Math.max(0, p.duration - 0.05) : t
      const clamp = Math.min(Math.max(0, t), Math.max(0, dur))
      p.currentTime = clamp
      setActiveT(clamp)
    }
    if (p.readyState >= 1) apply()
    else p.addEventListener('loadedmetadata', apply, { once: true })
    return () => p.removeEventListener('loadedmetadata', apply)
  }, [v.id])

  const seek = (t: number) => {
    const p = playerRef.current
    if (!p) return
    try {
      window.history.replaceState(null, '', `/videos/${v.id}?t=${Math.max(0, t).toFixed(1)}`)
    } catch {
      /* history unavailable: seek still works */
    }
    const go = () => {
      const dur = Number.isFinite(p.duration) && p.duration > 0 ? Math.max(0, p.duration - 0.05) : t
      p.currentTime = Math.min(Math.max(0, t), dur)
      if (prefs.autoplay) {
        const play = () => p.play().catch(() => {})
        if (p.readyState >= 2) play()
        else p.addEventListener('canplay', play, { once: true })
      }
    }
    if (p.readyState >= 1) go()
    else p.addEventListener('loadedmetadata', go, { once: true })
    setActiveT(t)
  }

  const copySummary = async () => {
    const text = [
      v.title,
      `${v.platform} · ${v.uploader} · ${fmtDate(v.upload_date)} · ${v.duration_label}`,
      v.url,
      '',
      shownSummary,
      '',
      `Datos: ${v.stats.views ?? '—'} visitas · ${v.stats.likes ?? '—'} me gusta · ${v.stats.comments ?? '—'} comentarios`,
      `Análisis: http://127.0.0.1:8000${v.analysis}`,
    ].join('\n')
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1600)
      toast.show({ tone: 'success', title: 'Resumen copiado', body: v.title })
    } catch {
      toast.show({ tone: 'error', title: 'No se pudo copiar', body: 'El navegador bloqueó el portapapeles.' })
    }
  }

  const submitNote = (e: FormEvent) => {
    e.preventDefault()
    const text = draft.trim()
    if (text.length < 3) {
      setNoteError('Escribe al menos unas palabras.')
      return
    }
    addNote(v.id, text)
    setDraft('')
    setNoteError(null)
    toast.show({ tone: 'success', title: 'Nota añadida', body: v.title })
  }

  return (
    <>
      <Link to="/videos" className="caps mb-5 inline-flex min-h-10 items-center gap-2 text-[10.5px] tracking-[0.2em] text-muted transition-colors hover:text-fg sm:min-h-0">
        <ArrowLeft className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
        Todos los videos
      </Link>

      <PageHeader
        eyebrow={
          <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="inline-flex items-center gap-2">
              <span aria-hidden="true" className="size-1.5 rounded-full" style={{ background: platformColor(v.platform_slug) }} />
              {v.platform}
            </span>
            <span aria-hidden="true" className="text-faint">·</span>
            <span>{v.uploader}</span>
            <span aria-hidden="true" className="text-faint">·</span>
            <span>{fmtDate(v.upload_date)}</span>
            <span aria-hidden="true" className="text-faint">·</span>
            <span>{statusLabel(v)}</span>
          </span>
        }
        title={v.title}
        actions={
          <>
            <Pill variant={isWatched ? 'solid' : 'outline'} icon={<Check strokeWidth={2} />} onClick={() => toggleWatched(v.id)}>
              {isWatched ? 'Revisado' : 'Marcar revisado'}
            </Pill>
            <Pill
              variant="outline"
              icon={copied ? <Check strokeWidth={2} /> : <Copy strokeWidth={1.75} />}
              onClick={() => void copySummary()}
            >
              {copied ? 'Copiado' : 'Copiar resumen'}
            </Pill>
            <a href={v.url} target="_blank" rel="noopener noreferrer" className={pillClass('ghost', 'md')}>
              <ExternalLink className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
              <span className="-mr-[0.26em]">Ver original</span>
            </a>
          </>
        }
      />

      <section
        aria-label="Métricas del video"
        className="grid grid-cols-2 border-b border-line sm:grid-cols-4 [&>*]:border-line [&>*:nth-child(odd)]:border-r sm:[&>*:not(:last-child)]:border-r [&>*:nth-child(-n+2)]:border-b sm:[&>*:nth-child(-n+2)]:border-b-0"
      >
        <Kpi size="sm" label="Duración" value={v.duration_s} format={() => v.duration_label} note={`${v.frames.length} fotogramas cada ${v.frame_interval || '?'} s`} delay={60} />
        <Kpi size="sm" label="Visitas" value={v.stats.views ?? 0} format={fmtCompact} note={v.stats.views == null ? 'sin dato' : fmtNumber(v.stats.views)} delay={110} />
        <Kpi size="sm" label="Me gusta / comentarios" value={v.stats.likes ?? 0} format={fmtCompact} note={`${fmtCompact(v.stats.comments)} comentarios · ${fmtPercent(engagement(v))} engagement`} delay={160} />
        <Kpi size="sm" label="Estado del análisis" value={doneSteps.length} format={(n) => `${Math.round(n)}/${CHECKLIST_STEPS.length}`} note={v.sections.length ? `${v.sections.length} secciones escritas` : 'sin secciones'} alert={doneSteps.length < CHECKLIST_STEPS.length} delay={210} />
      </section>

      {/* Two columns on desktop: sticky player + tabbed study. The page itself scrolls. */}
      <div className="mt-8 grid items-start gap-8 lg:grid-cols-[minmax(0,360px)_minmax(0,1fr)]">
        <div className="flex flex-col gap-6 lg:sticky lg:top-6">
          <Panel id="player" title="Video" meta={v.duration_label} className="animate-rise [animation-delay:140ms]">
            <div className="mt-5 overflow-hidden rounded-[3px] border border-line bg-black">
              {v.video && !videoFailed ? (
                <video
                  ref={playerRef}
                  controls
                  playsInline
                  preload="metadata"
                  src={v.video}
                  onError={() => setVideoFailed(true)}
                  className="mx-auto block max-h-[62vh] w-full object-contain"
                  aria-label={`Video ${v.title}`}
                />
              ) : (
                <p className="px-4 py-10 text-center text-[13px] text-muted">
                  El archivo de video local no está disponible. Ejecuta <code className="font-mono">extract.py</code> para descargarlo.
                </p>
              )}
            </div>
            <dl className="mt-5 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-[13px]">
              <dt className="text-muted">Autor</dt>
              <dd className="text-right">{v.uploader}</dd>
              <dt className="text-muted">Plataforma</dt>
              <dd className="text-right">{v.platform}</dd>
              <dt className="text-muted">Fecha</dt>
              <dd className="text-right">{fmtDate(v.upload_date)}</dd>
              <dt className="text-muted">Idioma</dt>
              <dd className="text-right">{v.language ?? '—'}</dd>
              <dt className="text-muted">Fotogramas</dt>
              <dd className="text-right">{v.frames.length} · cada {v.frame_interval || '—'} s</dd>
              <dt className="text-muted">Archivos</dt>
              <dd className="text-right">
                <a href={v.analysis} target="_blank" rel="noopener noreferrer" className="underline decoration-line underline-offset-2 hover:decoration-fg">analysis.md</a>
                <span aria-hidden="true" className="text-faint"> · </span>
                <a href={v.report} target="_blank" rel="noopener noreferrer" className="underline decoration-line underline-offset-2 hover:decoration-fg">report.md</a>
              </dd>
            </dl>
          </Panel>

          <Panel id="checklist" title="Checklist de revisión" meta={`${doneSteps.length}/${CHECKLIST_STEPS.length}`} className="animate-rise [animation-delay:220ms]">
            <Progress value={doneSteps.length / CHECKLIST_STEPS.length} label="Progreso de la revisión" className="mt-5" />
            <ul className="mt-5 space-y-3">
              {CHECKLIST_STEPS.map((step) => (
                <li key={step}>
                  <Checkbox label={step} strike checked={doneSteps.includes(step)} onChange={() => toggleCheck(v.id, step)} />
                </li>
              ))}
            </ul>
            {doneSteps.length > 0 && (
              <button
                type="button"
                onClick={() => {
                  resetChecks(v.id)
                  toast.show({ tone: 'info', title: 'Checklist reiniciada' })
                }}
                className="caps mt-4 inline-flex min-h-8 cursor-pointer items-center gap-1.5 text-[10px] tracking-[0.2em] text-muted hover:text-fg"
              >
                <RotateCcw className="size-3" strokeWidth={1.75} aria-hidden="true" />
                Reiniciar
              </button>
            )}
          </Panel>
        </div>

        <div className="min-w-0">
          {trLangs.length > 0 && (
            <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
              <Select
                label="Idioma del contenido"
                options={[
                  { value: '', label: 'Original' },
                  ...trLangs.map((code) => ({ value: code, label: `${langLabel(code)} · traducción` })),
                ]}
                value={lang}
                onChange={(e) => setPrefs({ contentLang: e.target.value })}
                className="w-[230px]"
              />
              <p className="pb-2 text-[12px] leading-snug text-muted">
                {lang
                  ? `Traducción automática (${langLabel(lang)}) · el original sigue disponible en cada línea.`
                  : `Disponible en ${trLangs.map(langLabel).join(', ')}.`}
              </p>
            </div>
          )}

          <TextTabs
            label="Contenido del video"
            options={tabs}
            value={currentTab}
            onChange={setTab}
            format={(k) => {
              if (k === 'transcripcion') return `${TAB_LABEL[k]} (${transcript.length})`
              if (k === 'fotogramas') return `${TAB_LABEL[k]} (${v.frames.length})`
              if (k === 'subtitulos') return `${TAB_LABEL[k]} (${captions.cues.length})`
              return TAB_LABEL[k]
            }}
            className="flex-wrap gap-x-6 gap-y-2 border-b border-line pb-3"
          />

          <Panel id="tab-panel" title={TAB_LABEL[currentTab]} meta={tabMeta(v, currentTab, lang)} className="mt-5 animate-rise [animation-delay:180ms]">
            {currentTab === 'estudio' && <Estudio sections={sections} translated={!!tr?.sections} missing="El análisis todavía no está escrito en analysis.md." />}
            {currentTab === 'transcripcion' && (
              <Transcripcion
                key={`${v.id}:${lang || 'orig'}`}
                segments={transcript}
                originals={tr?.transcript ? v.transcript : null}
                empty={transcript.length === 0}
                activeT={activeT}
                onSeek={seek}
                scale={prefs.transcriptScale}
                canSeek={!!v.video}
              />
            )}
            {currentTab === 'subtitulos' && (
              <Subtitulos cues={captions.cues} originals={tr?.captions ? v.captions.cues : null} tag={captions.tag} activeT={activeT} onSeek={seek} canSeek={!!v.video} />
            )}
            {currentTab === 'fotogramas' && <Fotogramas v={v} onOpen={setLightbox} onSeek={seek} canSeek={!!v.video} />}
            {currentTab === 'datos' && <Datos v={v} />}
          </Panel>

          <Panel id="notes" title="Notas" meta={`${mine.length} ${mine.length === 1 ? 'nota' : 'notas'}`} className="mt-8 animate-rise [animation-delay:300ms]">
            <form onSubmit={submitNote} className="mt-5 grid gap-3 sm:grid-cols-[1fr_auto] sm:items-start" noValidate>
              <TextArea
                label="Añadir una nota"
                hideLabel
                placeholder="Apunta lo que quieras recordar de este video…"
                value={draft}
                onChange={(e) => {
                  setDraft(e.target.value)
                  if (noteError) setNoteError(null)
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) submitNote(e)
                }}
                error={noteError}
                rows={2}
              />
              <button type="submit" className={pillClass('solid', 'md', 'sm:mt-1')}>
                <span className="-mr-[0.26em]">Añadir nota</span>
              </button>
            </form>
            {mine.length > 0 ? (
              <ol className="mt-5">
                {mine.map((n) => (
                  <li key={n.id} className="grid grid-cols-[1fr_auto] items-start gap-x-4 border-t border-line py-3.5">
                    <div className="min-w-0">
                      <p className="text-[14px] leading-snug whitespace-pre-wrap">{n.text}</p>
                      <p className="mt-0.5 font-mono text-[11.5px] text-muted">{fmtDate(n.date.replace(/-/g, ''))}</p>
                    </div>
                    <button
                      type="button"
                      aria-label="Borrar nota"
                      onClick={() => {
                        removeNote(v.id, n.id)
                        toast.show({ tone: 'info', title: 'Nota borrada' })
                      }}
                      className="-mt-1.5 grid size-8 cursor-pointer place-items-center rounded-full text-muted transition-colors hover:bg-fg/[0.07] hover:text-risk max-sm:size-10"
                    >
                      <Trash2 className="size-3.5" strokeWidth={1.75} />
                    </button>
                  </li>
                ))}
              </ol>
            ) : (
              <p className="mt-4 text-[13.5px] text-muted">Sin notas todavía. Las notas se guardan en este navegador.</p>
            )}
          </Panel>
        </div>
      </div>

      <Overlay open={lightbox !== null} onClose={() => setLightbox(null)} label="Imagen ampliada" kind="modal" className="max-w-[920px]">
        {lightbox && (
          <div className="p-4">
            <img src={lightbox} alt="Fotograma ampliado" className="block max-h-[76vh] w-full rounded-[3px] object-contain" />
            <p className="mt-3 text-center font-mono text-[11.5px] text-muted">Clic fuera o Esc para cerrar</p>
          </div>
        )}
      </Overlay>
    </>
  )
}

function tabMeta(v: Video, tab: TabKey, lang: string): string {
  const suffix = lang ? ` · ${langLabel(lang)}` : ''
  switch (tab) {
    case 'estudio':
      return `${v.sections.length} secciones${suffix}`
    case 'transcripcion':
      return `Whisper · ${v.language ?? 'sin idioma'}${lang && v.translations?.[lang]?.transcript ? ` → ${langLabel(lang)}` : ''}`
    case 'subtitulos':
      return (v.captions.tag ?? '') + (lang && v.translations?.[lang]?.captions ? ` → ${langLabel(lang)}` : '')
    case 'fotogramas':
      return `${v.sheets.length} hojas · ${v.frames.length} fotogramas`
    case 'datos':
      return 'meta.json'
  }
}

function Estudio({ sections, translated, missing }: { sections: Section[]; translated: boolean; missing: string }) {
  if (sections.length === 0) {
    return <p className="mt-5 text-[14px] text-muted">{missing}</p>
  }
  return (
    <div className="study mt-5">
      {translated && (
        <p className="mb-4 rounded-[3px] border border-line bg-bg/50 px-3 py-2 text-[12.5px] text-muted">
          Traducción automática del estudio. Ante cualquier duda, consulta el original con el selector de idioma.
        </p>
      )}
      {sections.map((s) => (
        <section key={s.title} className="study-block">
          <h3>{s.title}</h3>
          <div dangerouslySetInnerHTML={{ __html: s.html }} />
        </section>
      ))}
    </div>
  )
}

function foldText(text: string): string {
  return text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
}

function Transcripcion({ segments, originals, empty, activeT, onSeek, scale, canSeek }: { segments: TranscriptSegment[]; originals: TranscriptSegment[] | null; empty: boolean; activeT: number | null; onSeek: (t: number) => void; scale: number; canSeek: boolean }) {
  const [q, setQ] = useState('')
  const needle = foldText(q.trim())
  const rows = useMemo(
    () =>
      segments
        .map((s, i) => ({ s, original: originals?.[i]?.text, i }))
        .filter(({ s, original }) => !needle || foldText(s.text).includes(needle) || (original ? foldText(original).includes(needle) : false)),
    [segments, originals, needle],
  )
  if (empty) {
    return <p className="mt-5 text-[14px] text-muted">Sin transcripción de voz (Whisper no devolvió texto para este video).</p>
  }
  return (
    <div>
      <p className="mt-4 text-[13px] text-muted">Clic en una línea para saltar a ese momento del video.</p>
      <TextInput
        label="Filtrar líneas de la transcripción"
        hideLabel
        search
        type="search"
        placeholder="Filtrar líneas de la transcripción…"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        className="mt-4 max-w-[340px]"
      />
      <p className="mt-2 text-[12.5px] text-muted" aria-live="polite">
        {rows.length} de {segments.length} líneas{needle ? ` · «${q.trim()}»` : ''}
      </p>
      {rows.length === 0 ? (
        <p className="mt-5 rounded-[3px] border border-line bg-bg/50 px-4 py-5 text-[14px] text-muted">Ninguna línea coincide con «{q.trim()}».</p>
      ) : (
        <ol className="mt-4" style={{ fontSize: `${scale}px` }}>
          {rows.map(({ s, original, i }) => {
            const active = activeT === s.start
            const disabled = !canSeek
            return (
              <li key={`${s.start}-${i}`} className="border-t border-line">
                <button
                  type="button"
                  disabled={disabled}
                  onClick={() => onSeek(s.start)}
                  aria-label={`Ir a ${fmtTime(s.start)}: ${s.text}`}
                  className={cx(
                    'flex w-full cursor-pointer items-baseline gap-4 px-2 py-2.5 text-left transition-colors hover:bg-fg/[0.05] disabled:cursor-not-allowed disabled:opacity-55',
                    active && 'bg-fg/[0.07]',
                  )}
                >
                  <span className={cx('tnum shrink-0 rounded-[2px] px-1.5 py-0.5 font-mono text-[11.5px]', active ? 'bg-fg text-bg' : 'bg-fg/[0.07] text-muted')}>
                    {fmtTime(s.start)}
                  </span>
                  <span className="min-w-0 leading-relaxed">
                    <span className="block">{s.text}</span>
                    {original && original !== s.text && <span className="mt-0.5 block text-[12px] text-muted">{original}</span>}
                  </span>
                </button>
              </li>
            )
          })}
        </ol>
      )}
    </div>
  )
}

function Subtitulos({ cues, originals, tag, activeT, onSeek, canSeek }: { cues: SrtCue[]; originals: SrtCue[] | null; tag: string | null; activeT: number | null; onSeek: (t: number) => void; canSeek: boolean }) {
  if (cues.length === 0) {
    return <p className="mt-5 text-[14px] text-muted">Sin subtítulos para este idioma.</p>
  }
  return (
    <div>
      <p className="mt-4 text-[13px] text-muted">Subtítulos {tag} · clic para saltar.</p>
      <ol className="mt-4">
        {cues.map((c, i) => {
          const t = srtToSeconds(c.start)
          const active = activeT === t
          const original = originals?.[i]?.text
          return (
            <li key={`${c.start}-${i}`} className="border-t border-line">
              <button
                type="button"
                disabled={!canSeek}
                onClick={() => onSeek(t)}
                aria-label={`Ir a ${fmtTime(t)}: ${c.text}`}
                className={cx(
                  'flex w-full cursor-pointer items-baseline gap-4 px-2 py-2.5 text-left transition-colors hover:bg-fg/[0.05] disabled:cursor-not-allowed disabled:opacity-55',
                  active && 'bg-fg/[0.07]',
                )}
              >
                <span className={cx('tnum shrink-0 rounded-[2px] px-1.5 py-0.5 font-mono text-[11.5px]', active ? 'bg-fg text-bg' : 'bg-fg/[0.07] text-muted')}>
                  {fmtTime(t)}
                </span>
                <span className="min-w-0 text-[14.5px] leading-relaxed">
                  <span className="block">{c.text}</span>
                  {original && original !== c.text && <span className="mt-0.5 block text-[12px] text-muted">{original}</span>}
                </span>
              </button>
            </li>
          )
        })}
      </ol>
    </div>
  )
}

function Fotogramas({ v, onOpen, onSeek, canSeek }: { v: Video; onOpen: (src: string) => void; onSeek: (t: number) => void; canSeek: boolean }) {
  if (v.sheets.length === 0 && v.frames.length === 0) {
    return <p className="mt-5 text-[14px] text-muted">Sin fotogramas extraídos.</p>
  }
  return (
    <div className="mt-5">
      {v.sheets.length > 0 && (
        <>
          <h4 className="caps text-[10px] tracking-[0.2em] text-muted">Hojas de contacto</h4>
          <div className="mt-3 flex flex-col gap-4">
            {v.sheets.map((s, i) => (
              <button key={s} type="button" onClick={() => onOpen(s)} className="block cursor-zoom-in overflow-hidden rounded-[3px] border border-line text-left transition-opacity hover:opacity-90">
                <img src={s} alt={`Hoja de contacto ${i + 1}`} loading="lazy" className="block w-full" />
              </button>
            ))}
          </div>
        </>
      )}
      {v.frames.length > 0 && (
        <>
          <h4 className="caps mt-7 text-[10px] tracking-[0.2em] text-muted">Fotogramas individuales</h4>
          <p className="mt-2 text-[12.5px] text-muted">Clic en un fotograma para reproducir el video desde ese segundo; el icono de la esquina lo amplía.</p>
          <ul className="mt-3 grid grid-cols-3 gap-3 sm:grid-cols-4">
            {v.frames.map((f, i) => (
              <li key={f} className="group relative">
                <button
                  type="button"
                  disabled={!canSeek}
                  onClick={() => onSeek(i * v.frame_interval)}
                  aria-label={`Reproducir desde ${fmtTime(i * v.frame_interval)}`}
                  className="relative block aspect-[9/16] w-full cursor-pointer overflow-hidden rounded-[2px] border border-line bg-bg transition-opacity disabled:cursor-not-allowed disabled:opacity-55"
                >
                  <img src={f} alt={`Fotograma ${i + 1}`} loading="lazy" className="size-full object-cover transition-transform duration-500 group-hover:scale-[1.04]" />
                  <span className="tnum absolute bottom-1.5 left-1.5 rounded-[2px] bg-bg/85 px-1.5 py-0.5 font-mono text-[10px] text-fg backdrop-blur-sm">
                    {fmtTime(i * v.frame_interval)}
                  </span>
                </button>
                <button
                  type="button"
                  onClick={() => onOpen(f)}
                  aria-label={`Ampliar fotograma de ${fmtTime(i * v.frame_interval)}`}
                  className="absolute top-1.5 right-1.5 grid size-7 cursor-zoom-in place-items-center rounded-full bg-bg/85 text-fg opacity-0 backdrop-blur-sm transition-opacity group-hover:opacity-100 focus-visible:opacity-100 max-sm:opacity-100"
                >
                  <Maximize2 className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}

function Datos({ v }: { v: Video }) {
  const rows: Array<[string, ReactNode]> = [
    ['Id', <span key="id" className="font-mono">{v.id}</span>],
    ['URL', <a key="url" href={v.url} target="_blank" rel="noopener noreferrer" className="underline decoration-line underline-offset-2 hover:decoration-fg">{v.url}</a>],
    ['Plataforma', v.platform],
    ['Autor', v.uploader],
    ['Fecha', fmtDate(v.upload_date)],
    ['Duración', `${v.duration_s} s (${v.duration_label})`],
    ['Visitas', fmtNumber(v.stats.views)],
    ['Me gusta', fmtNumber(v.stats.likes)],
    ['Comentarios', fmtNumber(v.stats.comments)],
    ['Engagement', fmtPercent(engagement(v))],
    ['Idioma (Whisper)', v.language ?? '—'],
    ['Fotogramas', `${v.frames.length} cada ${v.frame_interval || '—'} s`],
    ['Traducciones', Object.keys(v.translations ?? {}).length ? Object.keys(v.translations ?? {}).sort().map(langLabel).join(' · ') : '—'],
    [
      'Expediente',
      <span key="exp">
        <a href={`/extracts/${v.id}/context.md`} target="_blank" rel="noopener noreferrer" className="underline decoration-line underline-offset-2 hover:decoration-fg">
          context.md
        </a>
        {v.notes ? (
          <>
            <span aria-hidden="true" className="text-faint"> · </span>
            <a href={`/extracts/${v.id}/notes.md`} target="_blank" rel="noopener noreferrer" className="underline decoration-line underline-offset-2 hover:decoration-fg">
              notes.md
            </a>
          </>
        ) : null}
      </span>,
    ],
    ['Estado', statusLabel(v)],
  ]
  return (
    <div className="mt-5">
      <h4 className="caps text-[10px] tracking-[0.2em] text-muted">Descripción</h4>
      <div className="mt-2 rounded-[4px] border border-line bg-bg/50 px-4 py-3 text-[13.5px] leading-relaxed whitespace-pre-wrap text-muted">
        {v.description || '(sin descripción)'}
      </div>
      <table className="mt-6 w-full max-w-[620px] text-[13.5px]">
        <tbody>
          {rows.map(([k, val]) => (
            <tr key={k} className="border-b border-line">
              <th scope="row" className="w-[38%] py-2.5 pr-4 text-left font-normal text-muted">{k}</th>
              <td className="py-2.5 break-words">{val}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {v.files.length > 0 && (
        <>
          <h4 className="caps mt-7 text-[10px] tracking-[0.2em] text-muted">Archivos del expediente</h4>
          <p className="mt-2 leading-relaxed text-muted">
            {v.files.map((f, i) => (
              <span key={f}>
                {i > 0 && <span aria-hidden="true" className="text-faint"> · </span>}
                <code className="font-mono text-[12px] text-fg">{f}</code>
              </span>
            ))}
          </p>
        </>
      )}
    </div>
  )
}
