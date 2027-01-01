import { useMemo, useState } from 'react'

import { BarList, type BarItem } from '../app/BarList'
import { DataTable, type Column } from '../components/DataTable'
import { EmptyState } from '../components/EmptyState'
import { Kpi } from '../components/Kpi'
import { Link } from '../components/Link'
import { Panel } from '../components/Panel'
import { TextTabs } from '../components/TextTabs'
import { platformColor, type Video } from '../data'
import { fmtCompact, fmtDate, fmtDuration } from '../lib/format'
import { analyzedCount, platformBars, statusLabel, totalDuration, totalFrames, totalViews } from '../lib/metrics'
import { navigate } from '../lib/router'
import { useStore } from '../lib/store'

const ALL = 'all'

export function Overview() {
  const { videos, platforms, stats } = useStore()
  const [platform, setPlatform] = useState<string>(ALL)

  const options = useMemo(() => [ALL, ...platforms.map((p) => p.slug)], [platforms])
  const current = options.includes(platform) ? platform : ALL
  const visible = useMemo(() => (current === ALL ? videos : videos.filter((v) => v.platform_slug === current)), [videos, current])

  const dur = totalDuration(visible)
  const frames = totalFrames(visible)
  const views = totalViews(visible)
  const done = analyzedCount(visible)

  const bars = useMemo<BarItem[]>(
    () =>
      platformBars(visible, platforms).map((p) => ({
        key: p.slug,
        label: p.label,
        value: p.count,
        display: `${p.count} ${p.count === 1 ? 'video' : 'videos'} · ${fmtCompact(p.views)} visitas`,
        color: platformColor(p.slug),
        sub: fmtDuration(p.duration),
      })),
    [visible, platforms],
  )

  const columns = useMemo<Column<Video>[]>(
    () => [
      {
        key: 'title',
        label: 'Video',
        width: 'minmax(220px, 1fr)',
        sort: (v) => v.title.toLowerCase(),
        cell: (v) => <span className="block truncate font-sans text-[15px]">{v.title}</span>,
      },
      {
        key: 'platform',
        label: 'Plataforma',
        width: '120px',
        sort: (v) => v.platform,
        cell: (v) => (
          <span className="flex items-center gap-2">
            <span aria-hidden="true" className="size-2 shrink-0 rounded-sm" style={{ background: platformColor(v.platform_slug) }} />
            <span className="caps text-[10px] tracking-[0.18em] text-muted">{v.platform}</span>
          </span>
        ),
      },
      {
        key: 'uploader',
        label: 'Autor',
        width: 'minmax(110px, 0.6fr)',
        sort: (v) => v.uploader.toLowerCase(),
        cell: (v) => <span className="block truncate font-sans text-[13.5px] text-muted">{v.uploader}</span>,
      },
      {
        key: 'duration',
        label: 'Duración',
        width: '84px',
        align: 'right',
        sort: (v) => v.duration_s,
        cell: (v) => v.duration_label,
      },
      {
        key: 'date',
        label: 'Fecha',
        width: '104px',
        sort: (v) => v.upload_date,
        cell: (v) => <span className="text-[12.5px] text-muted">{fmtDate(v.upload_date)}</span>,
      },
      {
        key: 'status',
        label: 'Estado',
        width: '112px',
        sort: (v) => v.status,
        cell: (v) => (
          <span className="caps inline-flex items-center gap-2 text-[10px] tracking-[0.16em]">
            <span aria-hidden="true" className={v.status === 'complete' ? 'size-1.5 rounded-full bg-risk' : 'size-1.5 rounded-full bg-mid'} />
            {statusLabel(v)}
          </span>
        ),
      },
      {
        key: 'views',
        label: 'Visitas',
        width: '84px',
        align: 'right',
        sort: (v) => v.stats.views ?? -1,
        cell: (v) => fmtCompact(v.stats.views),
      },
    ],
    [],
  )

  return (
    <>
      <h2 className="sr-only" tabIndex={-1} data-page-title>
        Resumen
      </h2>

      <section
        aria-label="Métricas del archivo"
        className="mt-6 grid animate-rise grid-cols-2 border-y border-line sm:mt-[26px] sm:grid-cols-4 [&>*]:border-line [&>*:nth-child(odd)]:border-r sm:[&>*:not(:last-child)]:border-r [&>*:nth-child(-n+2)]:border-b sm:[&>*:nth-child(-n+2)]:border-b-0"
      >
        <Kpi size="sm" label="Videos" value={visible.length} format={(n) => String(Math.round(n))} note={`${stats.platforms} plataformas`} delay={40} />
        <Kpi size="sm" label="Duración total" value={dur} format={fmtDuration} note={`${done} de ${visible.length} analizados`} delay={90} />
        <Kpi size="sm" label="Fotogramas" value={frames} format={(n) => String(Math.round(n))} note="hojas de contacto revisadas" delay={140} />
        <Kpi size="sm" label="Visitas" value={views} format={fmtCompact} note="suma de las plataformas" delay={190} />
      </section>

      <div className="mt-10 flex animate-rise flex-wrap items-center justify-between gap-x-[52px] gap-y-3 [animation-delay:220ms] sm:mt-[54px]">
        <TextTabs
          label="Plataforma"
          variant="caps"
          options={options}
          value={current}
          onChange={setPlatform}
          format={(slug) => (slug === ALL ? 'Todas' : (platforms.find((p) => p.slug === slug)?.label ?? slug))}
          className="gap-5 sm:gap-7"
        />
        <span className="caps tnum text-[10.5px] text-muted" aria-live="polite">
          {visible.length} {visible.length === 1 ? 'video' : 'videos'} · {fmtDuration(dur)}
        </span>
      </div>

      <section aria-label="Archivo de videos" className="mt-7 animate-fade [animation-delay:300ms] sm:mt-9">
        {visible.length === 0 ? (
          <div className="rounded-[2px] bg-panel">
            <EmptyState title="No hay videos en esta plataforma">
              Elige otra plataforma o ejecuta <code className="font-mono text-[13px]">extract.py</code> con un enlace nuevo.
            </EmptyState>
          </div>
        ) : (
          <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {visible.map((v) => (
              <li key={v.id} className="animate-rise">
                <Link
                  to={`/videos/${v.id}`}
                  className="group flex h-full flex-col overflow-hidden rounded-[2px] bg-panel transition-[background-color] duration-200 hover:bg-raised focus-visible:bg-raised"
                >
                  <div className="relative aspect-[4/5] overflow-hidden bg-bg">
                    {v.thumbnail ? (
                      <img
                        src={v.thumbnail}
                        alt={`Fotograma de ${v.title}`}
                        loading="lazy"
                        className="size-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.03]"
                      />
                    ) : (
                      <div className="grid size-full place-items-center font-mono text-[12px] text-muted">Sin fotograma</div>
                    )}
                    <span className="caps absolute top-3 left-3 inline-flex items-center gap-2 rounded-full bg-bg/85 px-2.5 py-1.5 text-[9.5px] tracking-[0.18em] text-fg backdrop-blur-sm">
                      <span aria-hidden="true" className="size-1.5 rounded-full" style={{ background: platformColor(v.platform_slug) }} />
                      {v.platform}
                    </span>
                    <span className="tnum absolute right-3 bottom-3 rounded-full bg-bg/85 px-2.5 py-1.5 font-mono text-[11px] text-fg backdrop-blur-sm">
                      {v.duration_label}
                    </span>
                  </div>
                  <div className="flex flex-1 flex-col px-5 pt-4 pb-5">
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-[12.5px] text-muted">{v.uploader}</span>
                      <span className="caps inline-flex items-center gap-1.5 text-[9.5px] tracking-[0.16em] text-muted">
                        <span aria-hidden="true" className={v.status === 'complete' ? 'size-1.5 rounded-full bg-risk' : 'size-1.5 rounded-full bg-mid'} />
                        {statusLabel(v)}
                      </span>
                    </div>
                    <h3 className="mt-1.5 font-serif text-[21px] leading-[1.15] font-normal tracking-[-0.01em]">{v.title}</h3>
                    <p className="mt-2.5 line-clamp-3 text-[13.5px] leading-relaxed text-muted">{v.summary}</p>
                    <div className="tnum mt-auto flex flex-wrap items-center gap-x-4 gap-y-1 pt-4 font-mono text-[11.5px] text-muted">
                      <span>{fmtCompact(v.stats.views)} visitas</span>
                      <span>{v.transcript.length ? `${v.transcript.length} líneas` : 'sin voz'}</span>
                      <span>{v.frames.length} fotogramas</span>
                    </div>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      <div className="mt-10 grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)]">
        <Panel id="platforms" title="Actividad por plataforma" meta={`${bars.length} plataformas`} className="animate-rise [animation-delay:340ms]">
          <BarList label="Videos y visitas por plataforma" items={bars} />
          <dl className="mt-7 grid grid-cols-3 gap-4 border-t border-line pt-5">
            {platforms.map((p) => (
              <div key={p.slug}>
                <dt className="caps flex items-center gap-2 text-[9.5px] tracking-[0.18em] text-muted">
                  <span aria-hidden="true" className="size-1.5 rounded-full" style={{ background: platformColor(p.slug) }} />
                  {p.label}
                </dt>
                <dd className="tnum mt-1.5 font-mono text-[17px]">{p.count}</dd>
              </div>
            ))}
          </dl>
        </Panel>

        <Panel id="recent" title="Últimos videos" meta={`${visible.length} en el archivo`} className="animate-rise [animation-delay:380ms]">
          <div className="scroll-thin mt-5 -mx-5 overflow-x-auto px-5 sm:-mx-9 sm:px-9">
            <DataTable
              label="Últimos videos"
              columns={columns}
              rows={visible}
              rowKey={(v) => v.id}
              rowLabel={(v) => `Abrir ${v.title}`}
              onRowClick={(v) => navigate(`/videos/${v.id}`)}
              defaultSort={{ key: 'date', dir: -1 }}
              minWidth={820}
              enterDelay={120}
              empty={<EmptyState title="Sin videos">No hay videos para esta plataforma.</EmptyState>}
            />
          </div>
        </Panel>
      </div>

      <p className="mt-6 font-mono text-[11.5px] text-muted">
        <span aria-hidden="true" className="text-faint">↳</span> Clic en una tarjeta o fila para abrir la ficha completa. Atajo{' '}
        <kbd className="rounded-[4px] border border-line bg-raised px-1.5 py-0.5">/</kbd> busca en Videos.
      </p>
    </>
  )
}

