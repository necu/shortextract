import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'

import { AlertCircle, Check, Clock, Copy, ExternalLink, LoaderCircle, RefreshCw } from 'lucide-react'

import { Link } from '../components/Link'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { Pill, pillClass } from '../components/Pill'
import { TextArea, TextInput } from '../components/Field'
import { useToast } from '../components/Toast'
import { ANALYZE_LANGS, LANG_NAMES, type Job, type JobStatus } from '../data'
import { cx } from '../lib/cx'

const STATUS_LABEL: Record<JobStatus, string> = {
  queued: 'En cola',
  running: 'Ejecutando',
  awaiting_analysis: 'Esperando análisis',
  done: 'Terminado',
  error: 'Error',
}

function isActive(job: Job | null): boolean {
  return !!job && (job.status === 'queued' || job.status === 'running' || job.status === 'awaiting_analysis')
}

function validUrl(value: string): boolean {
  const v = value.trim()
  return v.length <= 2048 && /^https?:\/\/[^\s/]+\.[^\s/]+/i.test(v)
}

function StepIcon({ status }: { status: string }) {
  if (status === 'running') return <LoaderCircle aria-hidden="true" className="size-4 animate-spin text-risk" strokeWidth={2} />
  if (status === 'done') return <Check aria-hidden="true" className="size-4 text-fg" strokeWidth={2.25} />
  if (status === 'error') return <AlertCircle aria-hidden="true" className="size-4 text-risk" strokeWidth={2} />
  return <Clock aria-hidden="true" className="size-4 text-faint" strokeWidth={1.75} />
}

function stepDuration(job: Job): string {
  const done = job.steps.filter((s) => s.ended_at && s.started_at).length
  return `${done}/${job.steps.length} pasos`
}

export function NewAnalysis() {
  const toast = useToast()
  const [url, setUrl] = useState('')
  const [langs, setLangs] = useState<string[]>([])
  const [formError, setFormError] = useState<string | null>(null)
  const [serverError, setServerError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [job, setJob] = useState<Job | null>(null)
  const [jobs, setJobs] = useState<Job[]>([])
  const [apiDown, setApiDown] = useState(false)
  const [sseFallback, setSseFallback] = useState(false)
  const [copied, setCopied] = useState(false)
  const esRef = useRef<EventSource | null>(null)
  const promptRef = useRef<HTMLTextAreaElement>(null)

  const refreshJobs = useCallback(async () => {
    try {
      const res = await fetch('/api/jobs', { cache: 'no-store' })
      if (!res.ok) throw new Error('bad status')
      const data = await res.json()
      setJobs(Array.isArray(data.jobs) ? data.jobs : [])
      setApiDown(false)
    } catch {
      setApiDown(true)
    }
  }, [])

  useEffect(() => {
    void refreshJobs()
  }, [refreshJobs])

  // Live progress via SSE; fall back to polling when the stream fails.
  useEffect(() => {
    const id = job?.id
    if (!id || !isActive(job)) return
    let closed = false
    const apply = (next: Job) => {
      if (closed) return
      setJob(next)
      if (next.status === 'done' || next.status === 'error') {
        esRef.current?.close()
        esRef.current = null
        void refreshJobs()
      }
    }
    const es = new EventSource(`/api/jobs/${id}/events`)
    esRef.current = es
    es.addEventListener('update', (ev) => {
      try {
        apply(JSON.parse((ev as MessageEvent).data) as Job)
      } catch {
        /* ignore malformed frame */
      }
    })
    es.onerror = () => {
      if (!closed) setSseFallback(true)
    }
    return () => {
      closed = true
      es.close()
      if (esRef.current === es) esRef.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job?.id, job?.status])

  // Polling fallback (only when SSE failed and the job is still active).
  useEffect(() => {
    const id = job?.id
    if (!sseFallback || !id || !isActive(job)) return
    const t = window.setInterval(async () => {
      try {
        const res = await fetch(`/api/jobs/${id}`, { cache: 'no-store' })
        if (!res.ok) return
        const data = await res.json()
        if (data.job) {
          setJob(data.job as Job)
          if (data.job.status === 'done' || data.job.status === 'error') void refreshJobs()
        }
      } catch {
        /* keep trying */
      }
    }, 2000)
    return () => window.clearInterval(t)
  }, [sseFallback, job, refreshJobs])

  const toggleLang = (code: string) => {
    setLangs((prev) => (prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]))
  }

  const submit = async (e?: FormEvent) => {
    e?.preventDefault()
    setFormError(null)
    setServerError(null)
    setCopied(false)
    if (!validUrl(url)) {
      setFormError('Escribe una URL http:// o https:// válida (máximo 2048 caracteres).')
      return
    }
    setSubmitting(true)
    try {
      const res = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: url.trim(), langs }),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok || !data.ok) {
        if (res.status === 503) setApiDown(true)
        throw new Error(data.error || `El servidor respondió ${res.status}`)
      }
      setSseFallback(false)
      setJob(data.job as Job)
      void refreshJobs()
    } catch (err) {
      setServerError(err instanceof Error ? err.message : 'No se pudo enviar el trabajo')
    } finally {
      setSubmitting(false)
    }
  }

  const copyPrompt = async () => {
    if (!job?.prompt) return
    try {
      await navigator.clipboard.writeText(job.prompt)
      setCopied(true)
      toast.show({ tone: 'success', title: 'Instrucciones copiadas', body: 'Pégalas en Freebuff para escribir el estudio.' })
      window.setTimeout(() => setCopied(false), 2500)
    } catch {
      promptRef.current?.focus()
      promptRef.current?.select()
      toast.show({ tone: 'info', title: 'Selecciona el texto y copia con Ctrl+C' })
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Web local · análisis"
        title="Nuevo análisis"
        lede="Pega el enlace de un video o reel. La extracción, la transcripción y las traducciones corren en tu PC; el estudio lo escribe un agente a partir del prompt que te damos al final. Nada se envía a servicios de pago."
      />

      <div className="mt-8 grid animate-rise items-start gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,380px)] [animation-delay:80ms]">
        <div className="space-y-6">
          <Panel title="Nuevo trabajo" meta={job ? `${STATUS_LABEL[job.status]} · ${stepDuration(job)}` : 'URL del video'}>
            {apiDown && (
              <div role="alert" className="mt-4 rounded-[4px] border border-risk/60 bg-risk/[0.06] px-4 py-3 text-[13.5px] leading-relaxed text-fg">
                La API local no responde. Esta página solo funciona con <code className="font-mono text-[12px]">dashboard/serve.py</code>; con{' '}
                <code className="font-mono text-[12px]">bun run dev</code> no hay servidor de trabajos.
              </div>
            )}
            <form onSubmit={submit} className="mt-5 space-y-5" noValidate>
              <TextInput
                label="Enlace del video"
                type="url"
                inputMode="url"
                autoComplete="off"
                placeholder="https://www.instagram.com/reel/…"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                error={formError ?? undefined}
              />
              <fieldset>
                <legend className="caps mb-2 block text-[10px] tracking-[0.22em] text-muted">Traducir a (opcional)</legend>
                <div className="flex flex-wrap gap-2">
                  {ANALYZE_LANGS.map((code) => {
                    const on = langs.includes(code)
                    return (
                      <button
                        key={code}
                        type="button"
                        aria-pressed={on}
                        onClick={() => toggleLang(code)}
                        className={cx(
                          'caps inline-flex h-9 cursor-pointer items-center rounded-full border px-3.5 text-[11px] tracking-[0.12em] transition-colors',
                          on ? 'border-fg bg-fg text-bg' : 'border-line text-muted hover:border-fg/40 hover:text-fg',
                        )}
                      >
                        {LANG_NAMES[code] ?? code}
                      </button>
                    )
                  })}
                </div>
                <p className="mt-2 text-[12.5px] text-muted">
                  Sin selección no se traduce nada. Whisper es el paso más pesado; puedes usar un modelo más rápido con{' '}
                  <code className="font-mono text-[12px]">SHORTEXTRACT_MODEL=tiny</code>.
                </p>
              </fieldset>
              {serverError && (
                <div role="alert" className="rounded-[4px] border border-risk/60 bg-risk/[0.06] px-4 py-3 text-[13.5px] leading-relaxed text-fg">
                  {serverError}
                </div>
              )}
              <div className="flex flex-wrap items-center gap-3">
                <Pill type="submit" variant="solid" loading={submitting} disabled={apiDown} icon={<ExternalLink strokeWidth={1.75} />}>
                  Analizar
                </Pill>
                {job && !isActive(job) && (
                  <Pill variant="ghost" icon={<RefreshCw strokeWidth={1.75} />} onClick={() => void submit()}>
                    Reintentar
                  </Pill>
                )}
              </div>
            </form>
          </Panel>

          {job && (
            <Panel
              title="Progreso"
              meta={
                <span className="inline-flex items-center gap-2">
                  <span role="status">{STATUS_LABEL[job.status]}</span>
                  {sseFallback && isActive(job) && <span className="text-[11px] text-muted">(actualizando por sondeo)</span>}
                </span>
              }
            >
              <ol aria-live="polite" className="mt-4 border-t border-line">
                {job.steps.map((s) => (
                  <li key={s.key} className="flex items-start gap-3 border-b border-line py-3">
                    <span className="mt-0.5 shrink-0">
                      <StepIcon status={s.status} />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className={cx('text-[14px] leading-snug', s.status === 'pending' ? 'text-muted' : 'text-fg')}>
                        {s.label}
                        <span className="ml-2 text-[11.5px] text-muted">({s.status === 'pending' ? 'pendiente' : s.status === 'running' ? 'en curso' : s.status === 'done' ? 'hecho' : 'error'})</span>
                      </p>
                      {s.detail && <p className="mt-0.5 text-[12.5px] break-words text-muted">{s.detail}</p>}
                    </div>
                  </li>
                ))}
              </ol>

              {job.status === 'awaiting_analysis' && (
                <div className="mt-5 rounded-[4px] border-2 border-rule bg-bg/50 p-4">
                  <p className="caps text-[10px] tracking-[0.2em] text-risk">Traspaso al agente</p>
                  <h4 className="mt-1.5 font-serif text-[20px] leading-tight font-normal">El video ya está extraído: falta el estudio</h4>
                  <p className="mt-2 text-[13.5px] leading-relaxed text-muted">
                    Copia las instrucciones y pégalas en Freebuff (o en el agente que uses). El agente leerá las hojas de contacto, escribirá{' '}
                    <code className="font-mono text-[12px]">extracts/{job.video_id}/analysis.md</code> y esta página lo detectará sola. También puedes
                    escribir el archivo a mano.
                  </p>
                  <div className="mt-3 flex flex-wrap items-center gap-3">
                    <Pill variant="solid" icon={copied ? <Check strokeWidth={2} /> : <Copy strokeWidth={1.75} />} onClick={() => void copyPrompt()}>
                      {copied ? 'Copiado' : 'Copiar instrucciones para el agente'}
                    </Pill>
                    <Link to={`/videos/${job.video_id}`} className={pillClass('outline', 'md')}>
                      Ver ficha
                    </Link>
                    <a
                      href={`/extracts/${job.video_id}/analysis.md`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-[12.5px] text-muted underline decoration-line underline-offset-2 hover:text-fg"
                    >
                      analysis.md
                    </a>
                  </div>
                  <TextArea ref={promptRef} label="Instrucciones para el agente" value={job.prompt} readOnly rows={8} className="mt-4" />
                </div>
              )}

              {job.status === 'done' && (
                <div className="mt-5 rounded-[4px] border-2 border-rule bg-bg/50 p-4">
                  <p className="caps text-[10px] tracking-[0.2em] text-risk">Listo</p>
                  <h4 className="mt-1.5 font-serif text-[20px] leading-tight font-normal">Estudio terminado y revisado</h4>
                  <p className="mt-2 text-[13.5px] leading-relaxed text-muted">
                    {job.review && job.review.warnings.length > 0
                      ? `Sin errores · ${job.review.warnings.length} aviso(s): ${job.review.warnings.join('; ')}`
                      : 'Sin errores de revisión.'}
                  </p>
                  <div className="mt-3 flex flex-wrap items-center gap-3">
                    <Link to={`/videos/${job.video_id}`} className={pillClass('solid', 'md')}>
                      Ver ficha del video
                    </Link>
                    <a
                      href={`/extracts/${job.video_id}/context.md`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-[12.5px] text-muted underline decoration-line underline-offset-2 hover:text-fg"
                    >
                      context.md
                    </a>
                  </div>
                </div>
              )}

              {job.status === 'error' && (
                <div role="alert" className="mt-5 rounded-[4px] border border-risk/60 bg-risk/[0.06] p-4">
                  <p className="caps text-[10px] tracking-[0.2em] text-risk">Error</p>
                  <p className="mt-1.5 text-[13.5px] leading-relaxed text-fg">{job.error || 'El trabajo falló.'}</p>
                  {job.review && job.review.errors.length > 0 && (
                    <ul className="mt-2 list-disc pl-5 text-[13px] text-muted">
                      {job.review.errors.map((e, i) => (
                        <li key={i}>{e}</li>
                      ))}
                    </ul>
                  )}
                  {job.video_id && (
                    <div className="mt-3">
                      <Link to={`/videos/${job.video_id}`} className={pillClass('outline', 'sm')}>
                        Ver ficha
                      </Link>
                    </div>
                  )}
                </div>
              )}

              {job.log && (
                <details className="mt-5">
                  <summary className="caps cursor-pointer text-[10.5px] tracking-[0.18em] text-muted hover:text-fg">Registro del trabajo</summary>
                  <pre className="scroll-thin mt-2 max-h-56 overflow-auto rounded-[4px] border border-line bg-bg/60 p-3 font-mono text-[11.5px] leading-relaxed whitespace-pre-wrap text-muted">
                    {job.log}
                  </pre>
                </details>
              )}
            </Panel>
          )}
        </div>

        <Panel title="Trabajos recientes" meta={`${jobs.length}`}>
          {apiDown ? (
            <p className="mt-4 text-[13.5px] text-muted">Sin conexión con la API local.</p>
          ) : jobs.length === 0 ? (
            <p className="mt-4 text-[13.5px] text-muted">Aún no hay trabajos. Envía la primera URL para empezar.</p>
          ) : (
            <ul className="mt-4 border-t border-line">
              {jobs.map((j) => (
                <li key={j.id} className="border-b border-line py-3">
                  <div className="flex items-baseline justify-between gap-3">
                    <span className="caps text-[10px] tracking-[0.16em] text-risk">{STATUS_LABEL[j.status] ?? j.status}</span>
                    <span className="text-[11.5px] text-muted">{new Date(j.created_at).toLocaleString('es')}</span>
                  </div>
                  <p className="mt-1 truncate font-mono text-[12px] text-fg" title={j.url}>
                    {j.url}
                  </p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-3 text-[12px]">
                    {j.video_id && (
                      <Link to={`/videos/${j.video_id}`} className="underline decoration-line underline-offset-2 hover:decoration-fg">
                        Ver ficha
                      </Link>
                    )}
                    {j.prompt && (j.status === 'awaiting_analysis' || isActive(j)) && (
                      <button
                        type="button"
                        className="cursor-pointer text-muted underline decoration-line underline-offset-2 hover:text-fg"
                        onClick={() => {
                          setSseFallback(false)
                          setServerError(null)
                          setJob(j)
                        }}
                      >
                        Abrir progreso
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>
    </>
  )
}
