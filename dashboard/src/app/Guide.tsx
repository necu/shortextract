import type { ReactNode } from 'react'

import { Overlay } from '../components/Overlay'

function Step({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  return (
    <li className="grid grid-cols-[28px_1fr] gap-x-3 border-t border-line pt-5">
      <span className="tnum font-mono text-[12px] text-risk">{String(n).padStart(2, '0')}</span>
      <div>
        <h3 className="text-[15px] font-medium">{title}</h3>
        <div className="mt-1.5 space-y-2 text-[14px] leading-relaxed text-muted">{children}</div>
      </div>
    </li>
  )
}

const Code = ({ children }: { children: ReactNode }) => (
  <code className="rounded-[3px] bg-fg/[0.07] px-1 py-px font-mono text-[12.5px] text-fg">{children}</code>
)

export function Guide({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Overlay open={open} onClose={onClose} label="Guía" kind="modal">
      <div className="px-6 pt-8 pb-8 sm:px-9">
        <p className="caps text-[10.5px] text-muted">Guía</p>
        <h2 className="mt-2 pr-8 font-serif text-[28px] leading-tight font-normal tracking-[-0.01em]">Añadir un video al archivo</h2>
        <p className="mt-3 text-[14px] leading-relaxed text-muted">
          Este panel se construyó sobre el template de dashboard de Freebuff (Customer health) y se adaptó a videos: cada tarjeta
          sale de <Code>extracts/&lt;id&gt;/</Code> y de <Code>dashboard/public/data.json</Code>.
        </p>

        <ol className="mt-7 space-y-5">
          <Step n={1} title="Pedirlo desde la web o desde la terminal">
            <p>
              La vía más directa es la página <Code>Nuevo</Code>: pega el enlace, pulsa «Analizar» y verás cada paso en directo. Al
              terminar te da el prompt listo para copiar en Freebuff y escribir el estudio.
            </p>
            <p>O desde la raíz del proyecto:</p>
            <pre className="scroll-thin overflow-x-auto rounded-[4px] border border-line bg-bg/60 p-3.5 font-mono text-[12px] leading-relaxed text-fg">
              {`.venv/Scripts/python.exe extract.py "<url>"`}
            </pre>
            <p>
              Descarga el video, transcribe con Whisper, baja subtítulos de la plataforma y genera fotogramas, hojas de contacto,{' '}
              <Code>report.md</Code>, <Code>meta.json</Code> y una plantilla <Code>analysis.md</Code>.
            </p>
          </Step>
          <Step n={2} title="Escribir el análisis">
            <p>
              Lee las hojas de contacto de <Code>extracts/&lt;id&gt;/frames/</Code> y completa{' '}
              <Code>extracts/&lt;id&gt;/analysis.md</Code> con las secciones fijas (Resumen, Transcripción limpia, Qué se ve en
              pantalla, Datos y recursos extraídos, Estructura y técnicas, Puntos fuertes y débiles, Conclusiones y acciones).
            </p>
          </Step>
          <Step n={3} title="Regenerar el reporte y los datos del panel">
            <pre className="scroll-thin overflow-x-auto rounded-[4px] border border-line bg-bg/60 p-3.5 font-mono text-[12px] leading-relaxed text-fg">
              {`.venv/Scripts/python.exe extract.py --rebuild <id>\n.venv/Scripts/python.exe dashboard/build.py`}
            </pre>
            <p>
              <Code>--rebuild</Code> incrusta <Code>analysis.md</Code> en <Code>report.md</Code> sin volver a descargar ni
              transcribir. <Code>build.py</Code> escribe <Code>public/data.json</Code> y <Code>extracts/INDEX.md</Code>.
            </p>
          </Step>
          <Step n={4} title="Abrir el panel">
            <pre className="scroll-thin overflow-x-auto rounded-[4px] border border-line bg-bg/60 p-3.5 font-mono text-[12px] leading-relaxed text-fg">
              {`.venv/Scripts/python.exe dashboard/serve.py`}
            </pre>
            <p>
              Sirve <Code>http://127.0.0.1:8000/</Code> con fallback SPA y la carpeta <Code>extracts/</Code> en{' '}
              <Code>/extracts/</Code>. Para desarrollar con recarga: <Code>cd dashboard &amp;&amp; bun run dev</Code>.
            </p>
          </Step>
          <Step n={5} title="Dónde se guarda todo">
            <p>
              Las notas, la checklist, los videos revisados, las columnas y las preferencias se guardan en archivos del proyecto:{' '}
              <Code>dashboard/data/state.json</Code> y, por video, <Code>extracts/&lt;id&gt;/notes.md</Code>. El navegador conserva una
              copia de respaldo y puedes borrar los datos locales desde <Code>Ajustes</Code>.
            </p>
          </Step>
        </ol>
      </div>
    </Overlay>
  )
}
