import { useEffect, useMemo, useState } from 'react'

import { Columns3, Download, X } from 'lucide-react'

import { DataTable, type Column } from '../components/DataTable'
import { EmptyState } from '../components/EmptyState'
import { Checkbox, Select, TextInput } from '../components/Field'
import { PageHeader } from '../components/PageHeader'
import { Pill, pillClass } from '../components/Pill'
import { Popover } from '../components/Popover'
import { useToast } from '../components/Toast'
import { platformColor, type Video } from '../data'
import { downloadCsv, toCsv } from '../lib/csv'
import { fmtCompact, fmtDate, fmtDuration, fmtPercent } from '../lib/format'
import { EMPTY_FILTERS, engagement, filterVideos, languages, statusLabel, type VideoFilters } from '../lib/metrics'
import { navigate } from '../lib/router'
import { useStore } from '../lib/store'

const ORDER = ['status', 'title', 'platform', 'uploader', 'duration', 'date', 'views', 'likes', 'comments', 'engagement', 'frames', 'language'] as const
type ColKey = (typeof ORDER)[number]
const DEFAULT_COLUMNS: string[] = ['status', 'title', 'platform', 'uploader', 'duration', 'date', 'views', 'engagement']
const LABELS: Record<string, string> = {
  status: 'Estado',
  title: 'Título',
  platform: 'Plataforma',
  uploader: 'Autor',
  duration: 'Duración',
  date: 'Fecha',
  views: 'Visitas',
  likes: 'Me gusta',
  comments: 'Comentarios',
  engagement: 'Engagement',
  frames: 'Fotogramas',
  language: 'Idioma',
}

function readFilters(): VideoFilters {
  const p = new URLSearchParams(window.location.search)
  return {
    q: p.get('q') ?? '',
    platform: p.get('platform') ?? 'all',
    status: p.get('status') ?? 'all',
    language: p.get('language') ?? 'all',
  }
}

export function Videos() {
  const { videos, platforms, columns: saved, setColumns } = useStore()
  const toast = useToast()
  const [f, setF] = useState<VideoFilters>(readFilters)
  const visibleCols = saved ?? DEFAULT_COLUMNS

  // Filters live in the URL, so reload and back/forward keep them.
  useEffect(() => {
    const p = new URLSearchParams()
    for (const [k, v] of Object.entries(f)) if (v && v !== 'all') p.set(k, v)
    const qs = p.toString()
    window.history.replaceState(null, '', `/videos${qs ? `?${qs}` : ''}`)
  }, [f])

  const rows = useMemo(() => filterVideos(videos, f), [videos, f])
  const langs = useMemo(() => languages(videos), [videos])

  const all = useMemo<Column<Video>[]>(
    () => [
      {
        key: 'status',
        label: 'Estado',
        width: '108px',
        sort: (v) => v.status,
        cell: (v) => (
          <span className="caps inline-flex items-center gap-2 text-[10px] tracking-[0.16em]">
            <span aria-hidden="true" className={v.status === 'complete' ? 'size-1.5 rounded-full bg-risk' : 'size-1.5 rounded-full bg-mid'} />
            <span className="text-muted">{statusLabel(v)}</span>
          </span>
        ),
      },
      {
        key: 'title',
        label: 'Título',
        width: 'minmax(230px, 1fr)',
        sort: (v) => v.title.toLowerCase(),
        cell: (v) => <span className="block truncate font-sans text-[15px]">{v.title}</span>,
      },
      {
        key: 'platform',
        label: 'Plataforma',
        width: '112px',
        sort: (v) => v.platform,
        cell: (v) => (
          <span className="flex items-center gap-2">
            <span aria-hidden="true" className="size-2 shrink-0 rounded-sm" style={{ background: platformColor(v.platform_slug) }} />
            <span className="caps text-[10px] tracking-[0.16em] text-muted">{v.platform}</span>
          </span>
        ),
      },
      {
        key: 'uploader',
        label: 'Autor',
        width: 'minmax(110px, 0.55fr)',
        sort: (v) => v.uploader.toLowerCase(),
        cell: (v) => <span className="block truncate font-sans text-[13.5px] text-muted">{v.uploader}</span>,
      },
      {
        key: 'duration',
        label: 'Duración',
        width: '82px',
        align: 'right',
        sort: (v) => v.duration_s,
        cell: (v) => v.duration_label,
      },
      {
        key: 'date',
        label: 'Fecha',
        width: '102px',
        sort: (v) => v.upload_date,
        cell: (v) => <span className="text-[12.5px] text-muted">{fmtDate(v.upload_date)}</span>,
      },
      {
        key: 'views',
        label: 'Visitas',
        width: '82px',
        align: 'right',
        sort: (v) => v.stats.views ?? -1,
        cell: (v) => fmtCompact(v.stats.views),
      },
      {
        key: 'likes',
        label: 'Me gusta',
        width: '82px',
        align: 'right',
        sort: (v) => v.stats.likes ?? -1,
        cell: (v) => fmtCompact(v.stats.likes),
      },
      {
        key: 'comments',
        label: 'Comentarios',
        width: '96px',
        align: 'right',
        sort: (v) => v.stats.comments ?? -1,
        cell: (v) => fmtCompact(v.stats.comments),
      },
      {
        key: 'engagement',
        label: 'Engagement',
        width: '96px',
        align: 'right',
        sort: (v) => engagement(v) ?? -1,
        cell: (v) => fmtPercent(engagement(v)),
      },
      {
        key: 'frames',
        label: 'Fotogramas',
        width: '92px',
        align: 'right',
        sort: (v) => v.frames.length,
        cell: (v) => v.frames.length,
      },
      {
        key: 'language',
        label: 'Idioma',
        width: '80px',
        sort: (v) => v.language ?? 'zz',
        cell: (v) => <span className="text-[12.5px] text-muted">{v.language ?? '—'}</span>,
      },
    ],
    [],
  )

  const cols = all.filter((c) => visibleCols.includes(c.key))
  const minWidth = cols.reduce((s, c) => s + (parseInt(c.width.replace(/[^\d]/g, '').slice(0, 3), 10) || 100), 0) + 40
  const filtered = f.q !== '' || f.platform !== 'all' || f.status !== 'all' || f.language !== 'all'

  const toggleCol = (key: string) =>
    setColumns(visibleCols.includes(key) ? visibleCols.filter((k) => k !== key) : ORDER.filter((k) => k === key || visibleCols.includes(k)))

  const exportCsv = () => {
    const values: Record<ColKey, (v: Video) => string | number> = {
      status: (v) => statusLabel(v),
      title: (v) => v.title,
      platform: (v) => v.platform,
      uploader: (v) => v.uploader,
      duration: (v) => v.duration_s,
      date: (v) => v.upload_date,
      views: (v) => v.stats.views ?? '',
      likes: (v) => v.stats.likes ?? '',
      comments: (v) => v.stats.comments ?? '',
      engagement: (v) => {
        const e = engagement(v)
        return e == null ? '' : Math.round(e * 1000) / 10
      },
      frames: (v) => v.frames.length,
      language: (v) => v.language ?? '',
    }
    const keys = (['status', 'title', ...cols.map((c) => c.key).filter((k) => k !== 'status' && k !== 'title')] as ColKey[]).filter((k) =>
      cols.some((c) => c.key === k),
    )
    const header = keys.map((k) => LABELS[k] ?? k)
    const csv = toCsv([header, ...rows.map((v) => keys.map((k) => values[k](v)))])
    downloadCsv(`shortextract-videos-${new Date().toISOString().slice(0, 10)}.csv`, csv)
    toast.show({ tone: 'success', title: 'CSV exportado', body: `${rows.length} videos · ${keys.length} columnas` })
  }

  return (
    <>
      <PageHeader
        eyebrow={`${videos.length} ${videos.length === 1 ? 'video' : 'videos'}`}
        title="Videos"
        lede="Todos los videos del archivo con sus métricas. Filtra, elige columnas, ordena y exporta lo que ves."
        actions={
          <Pill variant="outline" icon={<Download strokeWidth={1.75} />} onClick={exportCsv} disabled={rows.length === 0}>
            Exportar CSV
          </Pill>
        }
      />

      <div className="relative z-30 mt-6 flex animate-rise flex-wrap items-end gap-3 [animation-delay:120ms]">
        <TextInput
          id="video-search"
          label="Buscar videos"
          hideLabel
          search
          type="search"
          placeholder="Buscar por título, autor o resumen   /"
          value={f.q}
          onChange={(e) => setF({ ...f, q: e.target.value })}
          className="w-full sm:w-[300px]"
        />
        <Select
          label="Plataforma"
          hideLabel
          options={[{ value: 'all', label: 'Todas las plataformas' }, ...platforms.map((p) => ({ value: p.slug, label: p.label }))]}
          value={f.platform}
          onChange={(e) => setF({ ...f, platform: e.target.value })}
          className="w-[calc(50%-6px)] sm:w-[190px]"
        />
        <Select
          label="Estado"
          hideLabel
          options={[
            { value: 'all', label: 'Cualquier estado' },
            { value: 'complete', label: 'Analizado' },
            { value: 'pending', label: 'Pendiente' },
          ]}
          value={f.status}
          onChange={(e) => setF({ ...f, status: e.target.value })}
          className="w-[calc(50%-6px)] sm:w-[160px]"
        />
        <Select
          label="Idioma"
          hideLabel
          options={[{ value: 'all', label: 'Cualquier idioma' }, ...langs]}
          value={f.language}
          onChange={(e) => setF({ ...f, language: e.target.value })}
          className="w-[calc(50%-6px)] sm:w-[150px]"
        />
        <Popover
          label="Columnas"
          align="left"
          trigger={(p) => (
            <button type="button" {...p} className={pillClass('ghost', 'md', 'h-[38px] max-sm:h-10')}>
              <Columns3 className="size-3.5" strokeWidth={1.75} />
              <span className="-mr-[0.26em]">Columnas</span>
            </button>
          )}
        >
          <p className="caps mb-3 text-[10px] tracking-[0.22em] text-muted">Mostrar columnas</p>
          <div className="space-y-2.5">
            {ORDER.map((key) => (
              <Checkbox
                key={key}
                label={LABELS[key] ?? key}
                checked={visibleCols.includes(key)}
                disabled={key === 'title'}
                onChange={() => toggleCol(key)}
              />
            ))}
          </div>
          <button
            type="button"
            onClick={() => setColumns(DEFAULT_COLUMNS)}
            className="caps mt-4 min-h-8 cursor-pointer text-[10px] tracking-[0.2em] text-muted hover:text-fg"
          >
            Restablecer columnas
          </button>
        </Popover>
        {filtered && (
          <Pill variant="ghost" icon={<X strokeWidth={1.75} />} onClick={() => setF(EMPTY_FILTERS)} className="h-[38px]">
            Limpiar
          </Pill>
        )}
      </div>

      <p className="caps tnum mt-6 text-[10.5px] text-muted" aria-live="polite">
        Mostrando {rows.length} de {videos.length} · {fmtDuration(rows.reduce((s, v) => s + v.duration_s, 0))} de video
      </p>

      <div className="mt-3 animate-rise rounded-[2px] bg-panel px-5 pt-5 pb-4 [animation-delay:200ms] sm:px-9 sm:pt-7 sm:pb-6">
        <DataTable
          key={visibleCols.join(',')}
          label="Videos"
          columns={cols}
          rows={rows}
          rowKey={(v) => v.id}
          rowLabel={(v) => `Abrir ${v.title}`}
          onRowClick={(v) => navigate(`/videos/${v.id}`)}
          defaultSort={{ key: 'date', dir: -1 }}
          minWidth={minWidth}
          enterDelay={150}
          className="-mx-5 px-5 sm:-mx-9 sm:px-9"
          empty={
            <EmptyState
              title="No hay videos que coincidan"
              action={
                <Pill variant="outline" onClick={() => setF(EMPTY_FILTERS)}>
                  Limpiar filtros
                </Pill>
              }
            >
              Nada coincide con “{f.q || 'estos filtros'}”. Prueba una búsqueda más corta u otro filtro.
            </EmptyState>
          }
        />
      </div>
    </>
  )
}
