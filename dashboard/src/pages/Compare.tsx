import { useMemo, useState } from 'react'

import { BarList, type BarItem } from '../app/BarList'
import { Checkbox } from '../components/Field'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { platformColor, type Video } from '../data'
import { fmtCompact, fmtDate, fmtDuration, fmtPercent } from '../lib/format'
import { engagement, statusLabel } from '../lib/metrics'
import { useStore } from '../lib/store'

const MAX = 4

type Row = { label: string; value: (v: Video) => string; tone?: (v: Video) => string }

const ROWS: Row[] = [
  { label: 'Plataforma', value: (v) => v.platform },
  { label: 'Autor', value: (v) => v.uploader },
  { label: 'Fecha', value: (v) => fmtDate(v.upload_date) },
  { label: 'Duración', value: (v) => v.duration_label },
  { label: 'Visitas', value: (v) => fmtCompact(v.stats.views) },
  { label: 'Me gusta', value: (v) => fmtCompact(v.stats.likes) },
  { label: 'Comentarios', value: (v) => fmtCompact(v.stats.comments) },
  { label: 'Engagement', value: (v) => fmtPercent(engagement(v)) },
  { label: 'Idioma', value: (v) => v.language ?? '—' },
  { label: 'Fotogramas', value: (v) => String(v.frames.length) },
  { label: 'Transcripción', value: (v) => (v.transcript.length ? `${v.transcript.length} líneas` : 'sin voz') },
  { label: 'Estado', value: (v) => statusLabel(v) },
]

export function Compare() {
  const { videos, docs } = useStore()
  const [selected, setSelected] = useState<string[]>(() => videos.slice(0, Math.min(3, videos.length)).map((v) => v.id))

  const picked = useMemo<Video[]>(() => selected.map((id) => videos.find((v) => v.id === id)).filter((v): v is Video => !!v), [selected, videos])

  const toggle = (id: string) =>
    setSelected((cur) => (cur.includes(id) ? cur.filter((x) => x !== id) : cur.length >= MAX ? cur : [...cur, id]))

  const bars = useMemo(() => {
    const views: BarItem[] = picked.map((v) => ({
      key: v.id,
      label: v.title,
      value: v.stats.views ?? 0,
      display: fmtCompact(v.stats.views),
      color: platformColor(v.platform_slug),
      sub: v.platform,
    }))
    const duration: BarItem[] = picked.map((v) => ({
      key: v.id,
      label: v.title,
      value: v.duration_s,
      display: v.duration_label,
      color: platformColor(v.platform_slug),
      sub: fmtDuration(v.duration_s),
    }))
    return { views, duration }
  }, [picked])

  return (
    <>
      <PageHeader
        eyebrow={`${videos.length} videos en el archivo`}
        title="Comparar"
        lede="Elige entre 2 y 4 videos para ver sus métricas lado a lado. Debajo está el estudio comparativo en Markdown, si existe."
      />

      <div className="mt-8 grid items-start gap-8 lg:grid-cols-[minmax(0,320px)_minmax(0,1fr)]">
        <Panel id="pick" title="Elige videos" meta={`${picked.length}/${MAX}`} className="animate-rise [animation-delay:100ms]">
          <ul className="mt-5 border-t border-line">
            {videos.map((v) => {
              const on = selected.includes(v.id)
              const full = !on && selected.length >= MAX
              return (
                <li key={v.id} className="border-b border-line py-3">
                  <Checkbox
                    label={
                      <span className="flex items-start gap-2">
                        <span aria-hidden="true" className="mt-[6px] size-1.5 shrink-0 rounded-full" style={{ background: platformColor(v.platform_slug) }} />
                        <span>{v.title}</span>
                      </span>
                    }
                    description={`${v.platform} · ${v.uploader} · ${v.duration_label}`}
                    checked={on}
                    disabled={full}
                    onChange={() => toggle(v.id)}
                  />
                </li>
              )
            })}
          </ul>
          <p className="mt-4 text-[12.5px] text-muted">
            {picked.length < 2 ? 'Marca al menos dos videos para comparar.' : 'Las métricas y las barras siguen tu selección.'}
          </p>
        </Panel>

        <div className="min-w-0 space-y-8">
          <Panel id="table" title="Métricas lado a lado" meta={`${picked.length} videos`} className="animate-rise [animation-delay:160ms]">
            {picked.length < 2 ? (
              <p className="mt-5 text-[14px] text-muted">Selecciona dos o más videos a la izquierda.</p>
            ) : (
              <div className="scroll-thin mt-5 -mx-5 overflow-x-auto px-5 sm:-mx-9 sm:px-9">
                <table className="w-full min-w-[620px] border-collapse text-[13.5px]" aria-label="Comparación de videos">
                  <thead>
                    <tr>
                      <th scope="col" className="caps w-[132px] border-b border-line pb-3 text-left text-[10px] tracking-[0.2em] font-normal text-muted">
                        Métrica
                      </th>
                      {picked.map((v) => (
                        <th key={v.id} scope="col" className="border-b border-line pb-3 pl-4 text-left align-bottom font-normal">
                          <span className="block font-serif text-[16px] leading-tight">{v.title}</span>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {ROWS.map((r) => (
                      <tr key={r.label} className="border-b border-line align-top">
                        <th scope="row" className="caps py-3 pr-4 text-left text-[9.5px] tracking-[0.18em] font-normal text-muted">
                          {r.label}
                        </th>
                        {picked.map((v) => (
                          <td key={v.id} className="tnum py-3 pl-4 font-mono text-[13px]">
                            {r.value(v)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>

          <div className="grid gap-8 lg:grid-cols-2">
            <Panel id="views" title="Visitas" meta="escala relativa" className="animate-rise [animation-delay:220ms]">
              <BarList label="Visitas por video" items={bars.views} />
            </Panel>
            <Panel id="duration" title="Duración" meta="escala relativa" className="animate-rise [animation-delay:260ms]">
              <BarList label="Duración por video" items={bars.duration} />
            </Panel>
          </div>

          {docs.map((doc) => (
            <Panel key={doc.slug} id={doc.slug} title={doc.title} meta="estudio comparativo" className="animate-rise [animation-delay:300ms]">
              <div className="study mt-5" dangerouslySetInnerHTML={{ __html: doc.html }} />
            </Panel>
          ))}
          {docs.length === 0 && (
            <Panel id="no-docs" title="Estudio comparativo" className="animate-rise [animation-delay:300ms]">
              <p className="mt-4 text-[14px] text-muted">
                No hay <code className="font-mono text-[13px]">extracts/ESTUDIO.md</code>. Escribe una comparación y vuelve a ejecutar{' '}
                <code className="font-mono text-[13px]">dashboard/build.py</code>.
              </p>
            </Panel>
          )}
        </div>
      </div>
    </>
  )
}
