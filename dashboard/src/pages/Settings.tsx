import { RotateCcw, Trash2 } from 'lucide-react'

import { Select, Slider, Switch } from '../components/Field'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { Pill } from '../components/Pill'
import { useToast } from '../components/Toast'
import { copy, langLabel } from '../data'
import { fmtNumber } from '../lib/format'
import { useStore } from '../lib/store'

const CMD = 'scroll-thin overflow-x-auto rounded-[4px] border border-line bg-bg/60 p-3.5 font-mono text-[12px] leading-relaxed text-fg'

export function Settings() {
  const { prefs, setPrefs, resetPrefs, platforms, notes, checks, watched, videos, stats, generated, languages, diskSync, clearLocal } = useStore()
  const toast = useToast()

  const noteCount = Object.values(notes).reduce((s, list) => s + list.length, 0)
  const checkCount = Object.values(checks).reduce((s, list) => s + list.length, 0)
  const watchedCount = Object.values(watched).filter(Boolean).length
  const hasLocal = noteCount + checkCount + watchedCount > 0

  return (
    <>
      <PageHeader
        eyebrow="Guardado en este navegador"
        title="Ajustes"
        lede="Preferencias de lectura y estado de los datos locales del panel."
        actions={
          <Pill variant="ghost" icon={<RotateCcw strokeWidth={1.75} />} onClick={() => { resetPrefs(); toast.show({ tone: 'info', title: 'Preferencias restablecidas' }) }}>
            Restablecer preferencias
          </Pill>
        }
      />

      <div className="mt-8 grid items-start gap-8 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <div className="space-y-8">
          <Panel id="prefs" title="Lectura" meta="preferencias" className="animate-rise [animation-delay:120ms]">
            <div className="mt-6 space-y-7">
              <Select
                label="Plataforma por defecto"
                options={[{ value: 'all', label: 'Todas las plataformas' }, ...platforms.map((p) => ({ value: p.slug, label: p.label }))]}
                value={prefs.platform}
                onChange={(e) => setPrefs({ platform: e.target.value })}
                className="max-w-[280px]"
              />
              <Select
                label="Idioma de lectura del contenido"
                options={[
                  { value: '', label: 'Original' },
                  ...languages.map((code) => ({ value: code, label: `${langLabel(code)} · traducción` })),
                ]}
                value={languages.includes(prefs.contentLang) ? prefs.contentLang : ''}
                onChange={(e) => setPrefs({ contentLang: e.target.value })}
                className="max-w-[280px]"
              />
              <p className="text-[12.5px] leading-relaxed text-muted">
                El idioma se aplica al estudio, la transcripción y los subtítulos de cada video. Para añadir idiomas, ejecuta{' '}
                <code className="font-mono text-[12px] text-fg">translate.py --to &lt;código&gt;</code> y reconstruye con{' '}
                <code className="font-mono text-[12px] text-fg">dashboard/build.py</code>.
              </p>
              <div className="flex items-start justify-between gap-6 border-t border-line pt-5">
                <div>
                  <p className="text-[14px]">Reproducir al pulsar una línea</p>
                  <p className="mt-1 text-[12.5px] text-muted">Si está apagado, la transcripción y los subtítulos solo mueven el cabezal sin reproducir.</p>
                </div>
                <Switch checked={prefs.autoplay} onChange={(v) => setPrefs({ autoplay: v })} label="Reproducir al pulsar una línea" />
              </div>
              <div className="border-t border-line pt-5">
                <Slider
                  label="Tamaño de letra de la transcripción"
                  value={prefs.transcriptScale}
                  min={12}
                  max={22}
                  step={1}
                  onChange={(v) => setPrefs({ transcriptScale: v })}
                  display={`${prefs.transcriptScale} px`}
                />
              </div>
            </div>
          </Panel>

          <Panel id="local" title="Datos locales" meta="localStorage" className="animate-rise [animation-delay:180ms]">
            <dl className="mt-6 grid grid-cols-3 gap-5">
              <div className="border-t border-line pt-3">
                <dt className="caps text-[10px] tracking-[0.22em] text-muted">Notas</dt>
                <dd className="tnum mt-1.5 font-mono text-[24px]">{noteCount}</dd>
              </div>
              <div className="border-t border-line pt-3">
                <dt className="caps text-[10px] tracking-[0.22em] text-muted">Checklist</dt>
                <dd className="tnum mt-1.5 font-mono text-[24px]">{checkCount}</dd>
              </div>
              <div className="border-t border-line pt-3">
                <dt className="caps text-[10px] tracking-[0.22em] text-muted">Revisados</dt>
                <dd className="tnum mt-1.5 font-mono text-[24px]">{watchedCount}</dd>
              </div>
            </dl>
            <p className="mt-5 text-[13px] leading-relaxed text-muted">
              Cada cambio se guarda en archivos del proyecto: <code className="font-mono text-[12.5px] text-fg">dashboard/data/state.json</code>{' '}
              y las notas y revisión de cada video en <code className="font-mono text-[12.5px] text-fg">extracts/&lt;id&gt;/notes.md</code>. El navegador
              (<code className="font-mono text-[12.5px] text-fg">shortextract:*</code>) queda como copia de respaldo.
            </p>
            <p className="mt-2 text-[12.5px] text-muted">
              Guardado en archivos:{' '}
              <span className={diskSync === 'off' ? 'text-risk' : 'text-fg'}>
                {diskSync === 'saved' ? 'activo' : diskSync === 'off' ? 'no disponible (sirve con dashboard/serve.py)' : 'comprobando…'}
              </span>
            </p>
            <Pill
              variant="danger"
              icon={<Trash2 strokeWidth={1.75} />}
              disabled={!hasLocal}
              className="mt-5"
              onClick={() => {
                clearLocal()
                toast.show({ tone: 'info', title: 'Datos locales borrados', body: 'Notas, checklist, vistos y columnas.' })
              }}
            >
              Borrar datos locales
            </Pill>
          </Panel>
        </div>

        <div className="space-y-8">
          <Panel id="pipeline" title="Pipeline" meta={`datos del ${generated || '—'}`} className="animate-rise [animation-delay:220ms]">
            <dl className="mt-6 grid grid-cols-2 gap-5">
              <div className="border-t border-line pt-3">
                <dt className="caps text-[10px] tracking-[0.22em] text-muted">Videos</dt>
                <dd className="tnum mt-1.5 font-mono text-[22px]">{stats.videos}</dd>
              </div>
              <div className="border-t border-line pt-3">
                <dt className="caps text-[10px] tracking-[0.22em] text-muted">Analizados</dt>
                <dd className="tnum mt-1.5 font-mono text-[22px]">{stats.analyzed}</dd>
              </div>
              <div className="border-t border-line pt-3">
                <dt className="caps text-[10px] tracking-[0.22em] text-muted">Fotogramas</dt>
                <dd className="tnum mt-1.5 font-mono text-[22px]">{stats.frames}</dd>
              </div>
              <div className="border-t border-line pt-3">
                <dt className="caps text-[10px] tracking-[0.22em] text-muted">Visitas</dt>
                <dd className="tnum mt-1.5 font-mono text-[22px]">{fmtNumber(stats.views)}</dd>
              </div>
            </dl>
            <pre className={`${CMD} mt-6`}>{`.venv/Scripts/python.exe extract.py "<url>"\n.venv/Scripts/python.exe extract.py --rebuild <id>\n.venv/Scripts/python.exe translate.py --to en fr pt\n.venv/Scripts/python.exe dashboard/build.py\n.venv/Scripts/python.exe dashboard/serve.py`}</pre>
            <p className="mt-3 text-[12.5px] leading-relaxed text-muted">
              {videos.length} videos leídos de <code className="font-mono text-[12px] text-fg">public/data.json</code>. Tras cambiar un análisis,
              ejecuta <code className="font-mono text-[12px] text-fg">--rebuild</code> y <code className="font-mono text-[12px] text-fg">build.py</code>.
            </p>
          </Panel>

          <Panel id="about" title="Base y créditos" className="animate-rise [animation-delay:260ms]">
            <p className="mt-4 text-[13.5px] leading-relaxed text-muted">
              {copy.title}: archivo de análisis de reels y shorts. Construido sobre el template de dashboard de Freebuff{' '}
              <span className="text-fg">Customer health</span> (React, Vite, Tailwind, Motion) y adaptado a videos: tipos, datos, páginas y
              componentes propios.
            </p>
            <p className="mt-3 text-[13.5px] leading-relaxed text-muted">
              Se conservan del template el sistema de diseño (tokens, Newsreader, IBM Plex Mono, Inter), el router, el store con
              localStorage, las tablas ordenables, los modales/drawer accesibles, los toasts y los atajos de teclado.
            </p>
          </Panel>
        </div>
      </div>
    </>
  )
}
