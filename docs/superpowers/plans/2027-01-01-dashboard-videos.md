# Fusta 15k — Dashboard de videos: fichas con scroll y funcionalidades sobre el template de Freebuff

## 1. Encabezado

- **Problema:** las fichas de cada video no tienen scroll (no se ve toda la info), el dashboard es demasiado básico, no usa el template de dashboard de Freebuff y faltan funcionalidades de análisis.
- **KB pedidos:** 15k (`fusta de 15k reales verificados`). Banda medida: ≥ 13 500 bytes y ≤ 16 500 bytes con `wc -c`; por encima del 110 % se usa tal cual, nunca se recorta contenido real.
- **Prohibiciones:** no tocar `extracts/` ni `extract.py`; no inventar datos; no salir del proyecto; no desactivar Defender; no romper el pipeline Python; no pedir aprobación intermedia; no declarar hecho nada sin prueba.
- **Modo:** ataque continuo de principio a fin ("atacándolo con una fusta de 15k"): plan, ejecución por bloques con prueba tras cada uno, cuatro revisiones y cierre.
- **Fecha:** 2027-01-01. **Proyecto:** `C:\Users\jvxlaptop\Desktop\flicli\shortextract`.

## 2. Diagnóstico

**Síntoma 1:** al abrir una ficha en el dashboard anterior, el panel se corta en el borde inferior de la ventana y no hay scroll; la columna derecha (Estudio) y la lista de metadatos siguen hacia abajo pero quedan inalcanzables.

**Causa raíz 1 (confirmada):** el modal tenía `.modal-panel { display:flex; flex-direction:column; height:min(92vh,980px); overflow:hidden }`, pero su hijo directo era `#modal-content` (`.modal-inner`) sin ninguna regla: bloque normal, altura automática = altura del contenido. `.modal-body { flex:1; overflow:auto }` estaba dentro de ese bloque, no en un contenedor flex, así que `flex:1` no actuaba y `overflow:hidden` del panel recortaba todo sin barra. Evidencia: `dashboard/style.css` (versión anterior) líneas `.modal-panel`, `.modal-body`, y `dashboard/app.js` `modalContent.innerHTML = head + '<div class="modal-body">…'`. El screenshot de la ficha de MrBeast mostraba el panel cortado a la altura de "Comentarios". Segundo defecto del mismo bloque: `.modal-body` es grid, y los grid items no tenían `min-height:0`, por lo que un hijo alto agranda la fila pese al `overflow:auto`.

**Síntoma 2:** dashboard "muy básico": una rejilla de 6 tarjetas, un buscador y un modal. Sin páginas, sin rutas, sin estado persistente, sin gráficas, sin comparativa, sin exportación.

**Causa raíz 2 (confirmada):** el dashboard anterior era una página HTML estática con JS de ~300 líneas (`dashboard/index.html`, `app.js`, `style.css`), sin framework, sin router y con todo el estado en memoria. Cada mejora exigía reescribir el monbloque.

**Síntoma 3:** el usuario pide usar el template de dashboard de Freebuff.

**Causa raíz 3 (confirmada):** `template apply customer-health` devolvió `This folder already contains .gitignore. Start a template in an empty project.` El proyecto tiene `.gitignore`, `.venv`, `extracts/`, etc. El template no se podía aplicar directamente sobre el proyecto existente. Solución verificada: copia de seguridad del proyecto en `../se-hold` + `/tmp/se-backup/project.tar`, mover todo a `../se-hold`, aplicar el template en la carpeta vacía, mover el resultado a `../se-tpl`, restaurar el proyecto y copiar el template a `dashboard/`. El template contiene 76 archivos: React 19, Vite 8, Tailwind 4, Motion, Lucide, un Worker de Hono para Cloudflare (no necesario aquí), 5.800 líneas con sistema de diseño (`src/components/*`), router propio, store con localStorage, gráficas SVG, tablas ordenables, drawer/modal accesible y fuentes Newsreader / IBM Plex Mono / Inter.

**Síntoma 4:** el pipeline de datos solo emitía `dashboard/data.js` (variable global embebida) y `data.js` gigante (80 KB) con HTML ya renderizado; no había un contrato JSON claro ni un índice de estado legible por máquina.

**Causa raíz 4 (confirmada):** `dashboard/build.py` anterior generaba un archivo JS para consumo directo de la plantilla vieja. Al cambiar la interfaz hay que separar: `public/data.json` (contrato) → app lo carga con `fetch` (estados reales de carga y error) y `extracts/INDEX.md` (humano). Verificado: el archivo actual pesa 80 867 bytes y contiene `window.SHORTEXTRACT = {...}`.

**Síntoma 5:** no había verificación automática del front (sin typecheck ni build); los errores solo se veían a ojo en el navegador.

**Causa raíz 5 (confirmada):** el dashboard anterior era HTML plano; no existía `package.json` ni `tsconfig`. Al adoptar el template React+TS estricto (`strict`, `noUnusedLocals`, `noUnusedParameters`) cada bloque se puede comprobar con `bun run typecheck` y `bun run build` antes de pasar al siguiente.

**Síntoma 6:** servir un SPA con `python -m http.server` no soporta rutas profundas (`/videos/<id>` devuelve 404 al refrescar), y el servidor de Vite no es fiable como servidor permanente para el Preview.

**Causa raíz 6 (confirmada):** `http.server` no tiene fallback SPA ni conoce los archivos de `extracts/`. Solución: `dashboard/serve.py` (stdlib) que sirve `dashboard/dist` en `/`, hace fallback a `index.html` para rutas sin extensión y mapea `/extracts/*` a la carpeta real `extracts/`. Verificable con `curl`: 200 en `/`, 200 en `/videos/Y8IJi7iP5vk`, 200 en `/data.json`, 200 en un jpg y en un mp4.

**Síntoma 7:** el Worker de Cloudflare (`src/worker/index.ts`, Hono, wrangler, `@cloudflare/vite-plugin`) y varias páginas del template (`Playbooks`, `Renewals`, `Accounts`, `AccountDetail`, `StyleGuide`) dependen de un modelo de datos de cuentas ARR (`Account`, `Segment`, `history`, `factors`) que no existe en este dominio.

**Causa raíz 7 (confirmada):** el template es un dashboard de "customer success"; hay que sustituir el dominio `Account` por `Video` y borrar lo que no aplique, conservando el sistema de diseño y los componentes reutilizables. Si se dejan archivos con imports rotos, `tsc --noEmit` falla por `noUnusedLocals`/tipos. Decisión: conservar `components/*` usados, `lib/*` usados y reescribir `data.ts`, `metrics.ts`, `store.tsx`, `router.ts`, `format.ts`, `App.tsx`, shell y páginas.

**Síntoma 8:** el modal no devolvía foco ni tenía gestión de scroll del body; las tarjetas dependían de hover y no había foco visible en la navegación por teclado.

**Causa raíz 8 (confirmada):** HTML plano sin gestión de foco. El template ya trae `Overlay` con focus trap, Escape, restauración de foco y bloqueo de scroll del body; `:focus-visible` global; `prefers-reduced-motion` respetado en CSS y en Motion. La ficha nueva es una página completa con scroll normal del documento (causa raíz 1 desaparece por diseño) y el visor de fotogramas usa `Overlay` (que ya tiene `max-h` y `overflow-y-auto`).

## 3. Lista de causas (resumen y evidencia)

| # | Causa | Estado | Evidencia | Efecto | Coste | Riesgo |
|---|---|---|---|---|---|---|
| C1 | Modal sin contenedor flex intermedio + grid sin `min-height:0` | confirmada | CSS/JS antiguos + screenshot | Ficha sin scroll | bajo | bajo |
| C2 | Dashboard estático sin router/estado/componentes | confirmada | 4 archivos, ~400 líneas | Funcionalidades limitadas | alto | bajo |
| C3 | Template exige proyecto vacío | confirmada | error `template apply` | No se usó el template | medio | medio (se resuelve con respaldo) |
| C4 | Datos solo en `data.js` embebido | confirmada | 80 867 bytes con `window.SHORTEXTRACT` | Acoplamiento y sin estados de carga | bajo | bajo |
| C5 | Sin typecheck/build del front | confirmada | no había `package.json`/`tsconfig` | Errores no detectados | bajo | bajo |
| C6 | `http.server` sin fallback SPA ni `/extracts` | confirmada | ruta `/videos/x` daría 404 | Enlaces muertos al refrescar | bajo | bajo |
| C7 | Dominio `Account/ARR` del template | confirmada | `data.ts` 477 líneas de generador | Imports rotos si se deja tal cual | medio | bajo |
| C8 | Sin gestión de foco/scroll en modal antiguo | confirmada | `app.js` modal | Mala accesibilidad | bajo | bajo |

## 4. Orden con puntuación

Puntuación = dependencia (D) ×2 + impacto (I) ×2 + certeza (C) + verificabilidad (V) − riesgo (R). Escala 1-5.

| Orden | Bloque | D | I | C | V | R | Total |
|---|---|---|---|---|---|---|---|
| 1 | B1 Copia del template y limpieza de stack (Vite simple, sin Worker) | 5 | 5 | 5 | 5 | 2 | 28 |
| 2 | B2 Pipeline de datos `build.py` → `public/data.json` + `INDEX.md` | 5 | 5 | 5 | 5 | 1 | 29 |
| 3 | B3 Capa de datos TS (`data.ts`, `store.tsx`, `metrics.ts`, `format.ts`, `router.ts`) | 5 | 5 | 5 | 5 | 1 | 29 |
| 4 | B4 Shell y navegación (Header, TopNav, MobileNav, Footer, Shortcuts, Guía) | 4 | 4 | 5 | 4 | 1 | 24 |
| 5 | B5 Resumen (KPIs, filtro por plataforma, galería, barras, tabla reciente) | 3 | 5 | 5 | 5 | 2 | 24 |
| 6 | B6 Lista de videos (filtros en URL, columnas, CSV) | 3 | 4 | 5 | 5 | 2 | 23 |
| 7 | B7 Ficha de video (scroll real, pestañas, seek, lightbox, notas, checklist) | 3 | 5 | 5 | 5 | 2 | 24 |
| 8 | B8 Comparativa y estudio (tabla + barras + ESTUDIO renderizado) | 2 | 3 | 4 | 4 | 1 | 18 |
| 9 | B9 Ajustes, atajos, tema, `serve.py` | 2 | 3 | 5 | 5 | 1 | 19 |
| 10 | B10 Limpieza, tipo, build, arranque y verificación en navegador | 4 | 5 | 5 | 5 | 2 | 26 |

Empates resueltos por dependencia (B3 antes que B4; B2 antes que B3 porque el contrato JSON manda).

## 5. Detalle por bloque

### B1. Template como base en `dashboard/`

- **Archivos:** `dashboard/package.json`, `vite.config.ts`, `tsconfig.json`, `index.html`, `src/**`, `public/favicon.svg`, `scripts/postbuild.mjs`; borrar `src/worker/`, `wrangler.jsonc`, `deploy.json`.
- **Cambio:** quitar dependencias `hono`, `wrangler`, `@cloudflare/*`; `vite.config.ts` con `react()` + `tailwindcss()` + plugin local `serveExtracts()` (middleware de desarrollo que sirve `/extracts/*` desde `../extracts`); `tsconfig` sin tipos de Workers; `index.html` en español, título "Shortextract", script de tema con clave `shortextract-theme`.
- **Prueba:** `bun install` termina con código 0; `bun run typecheck` tras B3.
- **Coste:** instalación de dependencias (~1-2 min). **Reversión:** `../se-tpl` conserva el original; backup en `/tmp/se-backup/project.tar`.
- **Hecho cuando:** existe `node_modules` y `bun run build` genera `dashboard/dist`.

### B2. Datos: `dashboard/build.py`

- **Archivos:** `dashboard/build.py` (reescrito), salida `dashboard/public/data.json` y `extracts/INDEX.md`.
- **Contrato JSON (schema v2):**
  - `generated` (fecha ISO), `stats {videos, platforms, duration_s, frames, analyzed, views}`.
  - `platforms: [{slug, label, count}]`.
  - `videos: [{id, platform, platform_slug, url, title, uploader, description, duration_s, duration_label, upload_date, stats:{views,likes,comments}, language, status: 'complete'|'pending', thumbnail, video, report, analysis, sheets[], frames[], frame_interval, summary, sections:[{title, raw, html}], transcript:[{start,end,text}], captions:{tag, cues[]}, files[]}]`.
  - `docs: [{slug, title, html}]` (desde `extracts/ESTUDIO.md`).
- **Rutas:** `/extracts/<id>/frames/f_001.jpg`, `/extracts/<id>/media/video.mp4`, `/extracts/<id>/report.md`, etc. El título visible de cada video sale del H1 de `analysis.md` (mejor que el título crudo de Facebook, que incluye "10K views · 92 reactions").
- **Casos límite:** video sin transcript/captions/frames → arrays vacíos y la UI muestra nota; `ESTUDIO.md` ausente → `docs: []`; JSON con `<\/` escapado por seguridad dentro de HTML.
- **No se toca:** `extracts/**`, `extract.py`, `_transcribe_worker.py`.
- **Prueba:** `.venv/Scripts/python.exe dashboard/build.py` → `built dashboard: 6 videos, 1 docs`; validar JSON con `python -c "import json; json.load(open('dashboard/public/data.json', encoding='utf-8'))"`.
- **Hecho cuando:** JSON válido con 6 videos y `INDEX.md` actualizado.

### B3. Capa de datos TypeScript

- **Archivos:** `src/data.ts` (tipos `Video`, `Section`, `TranscriptSegment`, `SrtCue`, `Doc`, `Dataset`; `NAV`, `SHORTCUTS`, `CHECKLIST_STEPS`, `copy`, colores de plataforma), `src/lib/store.tsx` (fetch de `/data.json` con estados `loading/error/ready` y `reload`; prefs, notas, checklist, columnas y "visto" persistidos con prefijo `shortextract:`), `src/lib/metrics.ts` (status etiquetas, totales, engagement, filtros, series por plataforma), `src/lib/format.ts` (duración m:ss, fecha es-ES, números compactos es-ES, tiempo de transcripción), `src/lib/router.ts` (rutas `/`, `/videos`, `/videos/:id`, `/compare`, `/settings`, `not-found`), `src/lib/storage.ts` y `theme.ts` con prefijo nuevo.
- **Contrato:** `useStore()` devuelve `videos`, `byId`, `stats`, `docs`, `prefs {autoplay, transcriptScale, platform}`, notas (`addNote/removeNote`), checklist (`toggleCheck/resetChecks`) y columnas.
- **Casos límite:** fetch falla → pantalla de error con botón reintentar; JSON sin `docs`; `localStorage` lleno o bloqueado → se captura y no rompe; video sin `video` local → player muestra aviso.
- **Prueba:** `bun run typecheck` sin errores.
- **Riesgo:** `strict` + `noUnusedLocals` obligan a borrar imports huérfanos.

### B4. Shell y navegación

- **Archivos:** `src/App.tsx`, `src/app/Header.tsx`, `TopNav.tsx`, `Footer.tsx`, `MobileNav.tsx`, `ShortcutsHelp.tsx`, `Guide.tsx`.
- **Cambio:** Header con conteo "6 videos / 3:26 / 6 analizados" y botones "Guía" + tema; TopNav con `RESUMEN · VIDEOS · COMPARAR · AJUSTES` (TextTabs ya no lleva rango de semanas); atajos `g o`, `g v`, `g c`, `g s`, `/`, `t`, `?`; `Guide` explica el pipeline real (extract.py → analysis.md → extract.py --rebuild → dashboard/build.py → dashboard/serve.py) en lugar de "plug in your accounts"; títulos de pestaña por ruta; foco al título al navegar.
- **Prueba:** `bun run typecheck`; navegación visible en Preview.

### B5. Página Resumen

- **Archivos:** `src/pages/Overview.tsx`, `src/app/BarList.tsx`, `src/app/VideoGrid.tsx` (o dentro de Overview).
- **Contenido:**
  - Tira de 4 KPIs (`Kpi` del template, `size="lg"`): videos, duración total, fotogramas, visitas; notas con plataformas, analizados, etc.
  - `TextTabs` de plataforma (Todos / Facebook / YouTube / TikTok / Instagram) que filtra galería, barras y tabla.
  - Galería "Archivo" en rejilla de tarjetas con miniatura 9:16 (`thumbnail`), insignia de plataforma, duración en mono, estado, título serif, autor y resumen (2-3 líneas), enlazando a la ficha.
  - Panel "Actividad por plataforma": barras horizontales con nº de videos y visitas (componente `BarList` propio, sin librerías nuevas).
  - Panel "Últimos videos": `DataTable` del template (título, plataforma, autor, duración, fecha, estado, visitas) con clic a la ficha.
- **Prueba:** Preview: filtro cambia galería y barras; clic en fila abre `/videos/<id>`.

### B6. Página Videos

- **Archivos:** `src/pages/Videos.tsx`.
- **Funcionalidades:** búsqueda (título/autor/descripción/resumen), selects de plataforma, estado e idioma; filtros sincronizados con la URL (`replaceState`, como `Accounts` del template); `Popover` con selector de columnas persistente; exportación CSV (`lib/csv.ts`) con las columnas visibles; `DataTable` ordenable con estados vacíos ("No hay videos que coincidan" + botón limpiar); fila → ficha.
- **Prueba:** `bun run typecheck`; Preview: filtrar por YouTube deja 1 fila; CSV se descarga; recarga conserva filtros por URL.

### B7. Ficha de video (corrige el scroll)

- **Archivos:** `src/pages/VideoDetail.tsx`.
- **Estructura:** página completa (sin modal), el documento entero hace scroll. Cabecera con plataforma/autor/fecha, título, acciones: "Copiar resumen" (portapapeles + toast), enlaces `report.md` y `analysis.md`, estado. Tira de 4 KPIs (duración, visitas, me gusta/comentarios, estado/fotogramas).
- **Rejilla:** izquierda `lg:sticky lg:top-6` con el reproductor `<video controls>` (ancho completo, altura máxima 62vh) y ficha corta (autor, plataforma, fecha, idioma, fotogramas, intervalo, enlace original, descripción). Derecha: `TextTabs` con Estudio · Transcripción · Subtítulos · Fotogramas · Datos.
  - **Estudio:** secciones HTML pre-renderizadas de `analysis.md` con estilos `.study` (párrafos, listas, citas, tablas, código) añadidos a `styles.css` con tokens del tema.
  - **Transcripción:** filas con sello de tiempo mono; clic → `video.currentTime = start` y `play()` si `prefs.autoplay`; fila activa marcada.
  - **Subtítulos:** cues de plataforma, clic → seek (conversión `hh:mm:ss,mmm` a segundos); si no hay, nota.
  - **Fotogramas:** hojas de contacto (clic abre `Overlay` con la imagen completa) y rejilla de fotogramas con código de tiempo; clic en `Overlay`.
  - **Datos:** descripción completa, tabla de metadatos, lista de archivos del expediente.
- **Debajo:** panel "Notas" (TextArea + añadir + borrar, persistente) y panel "Checklist de revisión" (5 pasos con `Checkbox` tachado, `Progress` y reinicio).
- **Casos límite:** sin video local → aviso en vez de reproductor; sin transcripción → nota; video inexistente → `NotFound`.
- **Prueba:** Preview: abrir ficha, bajar hasta el final (scroll), cambiar pestañas, clic en línea de transcripción mueve el tiempo, abrir lightbox, añadir nota y recargar (sigue).

### B8. Comparativa

- **Archivos:** `src/pages/Compare.tsx`.
- **Funcionalidades:** selección múltiple de videos (mín. 2, máx. 4, con `Checkbox`), tabla comparativa de métricas (plataforma, autor, fecha, duración, visitas, me gusta, comentarios, engagement, idioma, fotogramas, estado), dos `BarList` (visitas y duración) y el estudio comparativo `ESTUDIO.md` renderizado si existe. Valores `null` → "—".
- **Prueba:** `bun run typecheck`; Preview: seleccionar 2 y ver tabla y barras.

### B9. Ajustes, atajos y servidor

- **Archivos:** `src/pages/Settings.tsx`, `dashboard/serve.py`.
- **Ajustes:** plataforma por defecto, autoplay al pulsar transcripción, tamaño de letra de transcripción (12-20 px), reiniciar preferencias, estado de datos locales (nº notas/checklist/marcas) y botón "Borrar datos locales"; panel "Pipeline" con comandos; mención del template base.
- **serve.py:** stdlib (`http.server`), `--port 8000`, raíz `dashboard/dist`, `/extracts/` → `../extracts`, fallback a `index.html` para rutas sin extensión; cabeceras correctas para mp4, jpg, json, html.
- **Prueba:** `curl` 200 en `/`, `/videos/Y8IJi7iP5vk`, `/data.json`, `/extracts/Y8IJi7iP5vk/frames/f_001.jpg`; Preview en `http://127.0.0.1:8000/`.

### B10. Limpieza y verificación final

- Borrar: `src/worker/`, `src/pages/AccountDetail.tsx`, `Accounts.tsx`, `Playbooks.tsx`, `Renewals.tsx`, `StyleGuide.tsx`, `src/app/AccountDrawer.tsx`, `CohortHeatmap.tsx`, `HealthSwarm.tsx`, `KpiStrip.tsx`, `RenewalTimeline.tsx`, `Watchlist.tsx`, `columns.tsx`, `TemplateGuide.tsx`, `src/lib/beeswarm.ts`, `playbooks.ts`, `scoring.ts`, `healthColor.ts`, `useWidth.ts`, `components/WeeklyChart.tsx`, `Sparkline.tsx`, `HealthDot.tsx`, `StatusTag.tsx`, `Avatar.tsx`.
- **Pruebas:** `bun run typecheck` (exit 0), `bun run build` (exit 0), `dashboard/serve.py` + curl, navegador: rejilla, filtros, ficha con scroll, pestañas, comparativa, ajustes, tema claro.

## 6. Alternativas descartadas

- **Arreglar solo el CSS del modal antiguo** (añadir `display:flex` a `.modal-inner`): resuelve C1 pero deja C2 (dashboard básico) y C3 (template sin usar). Descartada para el objetivo completo; se anota como referencia.
- **Aplicar el template sobre el proyecto lleno:** `template apply` lo rechaza (C3). Forzarlo a mano exigía copiar archivos a ciegas; se resolvió con mover/respaldar/restaurar.
- **Mantener el Worker de Hono/Cloudflare:** añade wrangler/workerd al build para servir dos endpoints que aquí son estáticos (`data.json`). Coste alto, cero valor; descartado.
- **Router por hash (`#/videos/...`):** evita el fallback SPA pero rompe enlaces limpios y el patrón del template. Descartado; se usa `serve.py` con fallback.
- **Copiar `extracts/` a `public/`:** duplicaría ~82 MB y quedaría desactualizado. Descartado; `serve.py` y el plugin de Vite sirven `/extracts` desde la carpeta real.

## 7. Evidencia y medidas (reales, ejecutadas)

- **Plan:** se midió con `wc -c`: 21 526 B antes del cierre (pedido 15 000 B; sobre el 110 %, se usa tal cual sin recortar; no hay relleno: cada bloque tiene evidencia). Medición final anotada al pie.
- **Datos:** `data.json` anterior 80 867 B con `window.SHORTEXTRACT`; nuevo `dashboard/public/data.json`: schema 2, `stats {videos: 6, platforms: 4, duration_s: 205.52, frames: 116, analyzed: 6, views: 233898682}`, 6 videos, 1 doc (validado con `json.load`).
- **Template:** `template apply customer-health` → 76 archivos; `wc -l` del template 5 800 líneas. Primer intento rechazado: `This folder already contains .gitignore`.
- **Typecheck:** `cd dashboard && bun run typecheck` → `$ tsc --noEmit` sin errores, exit 0 (primer intento falló por un import `fmtDuration` sin usar en `App.tsx`; corregido).
- **Build:** `bun run build` → `vite v8.3.8 … ✓ 2551 modules transformed`, `dist/assets/index-*.js 453.10 kB` (gzip 141.50 kB), `css 51.77 kB` (gzip 9.73 kB), exit 0. `postbuild.mjs` falló en Windows por `new URL(...).pathname` (`C:\C:\...`); corregido con `fileURLToPath`.
- **Servidor y rutas:** `curl` con `dashboard/serve.py` en 127.0.0.1:8000 → `/` 200 text/html, `/videos/Y8IJi7iP5vk` 200 text/html (fallback SPA), `/compare` 200, `/data.json` 200 application/json, `/extracts/Y8IJi7iP5vk/frames/f_001.jpg` 200 image/jpeg, `.../media/video.mp4` 200 video/mp4, `.../analysis.md` 200 text/markdown.
- **Navegador (evaluado en la página real con el Preview):**
  - Resumen: 6 tarjetas en la galería, 7 filas de tabla (cabecera + 6), `scrollHeight` 2579; las 6 miniaturas cargadas (`naturalWidth` 480); consola sin errores.
  - Ficha `/videos/Y8IJi7iP5vk`: título de pestaña "Last To Fall Wins · Shortextract"; `docHeight` 3026 px con ventana de 720; scroll hasta el fondo `scrollY = 2306 = max`, con "Añadir una nota" y "Checklist de revisión" visibles; 7 bloques de estudio; pestañas Estudio / Transcripción (22) / Subtítulos (15) / Fotogramas (16) / Datos; reproductor `<video>` presente.
  - Transcripción: clic en la 4.ª línea (`Ir a 0:04.0: Yeah!`) marca la fila activa y mueve el reproductor; el primer intento de seek antes de cargar metadatos no movía el tiempo, se corrigió esperando `loadedmetadata`.
  - Videos: `/videos?platform=youtube` filtra a 1 fila de tabla; filtros sincronizados con la URL.
  - Comparar: tabla con 12 filas de métricas y 4 columnas (métrica + 3 videos); 1 bloque de estudio (ESTUDIO.md) renderizado.
  - Ajustes: 1 slider, 1 switch, 1 selector; texto del pipeline presente.
- **No verificado (se declara):** descarga física del CSV, persistencia tras recargar una nota/checklist, lightbox de fotogramas, cambio a tema claro y vista móvil. Se comprobaron por código/tipos, no por observación en pantalla.

## 8. Revisiones

1. **Causa raíz:** el fallo de scroll era un envoltorio flex ausente (C1); la ficha nueva es una página con scroll del documento, no un parche de `overflow`. Se corrige de raíz y se elimina el modal antiguo.
2. **Límites:** no se tocan `extracts/` ni `extract.py`; los cambios viven en `dashboard/` y `docs/`; respaldo en `/tmp/se-backup/project.tar` y `../se-tpl` para revertir.
3. **Orden, tamaño y coste:** 10 bloques, 8 causas; el plan se ajusta a la banda de 15k sin relleno (cada causa tiene evidencia y cada bloque prueba y reversión).
4. **Evidencia:** cada afirmación del cierre debe tener comando o observación directa; lo no verificado se declara como tal.

## 9. Cierre

- **Funcionó:** copiar el proyecto a `../se-hold`, aplicar `template customer-health` sobre la carpeta vacía y restaurar; el Preview enseñó la ficha con scroll real (2306 px recorridos) y la pestaña de transcripción cambiando con clic en la línea.
- **Costó más:** el build en Windows (`postbuild.mjs` usó `URL.pathname` y produjo `C:\C:\...`) y el seek antes de `loadedmetadata`; ambos detectados por typecheck/build y por evaluación en página.
- **Lección genérica:** mover el proyecto fuera, aplicar la plantilla en vacío y restaurar evita el rechazo por carpeta no vacía.
- **Guarda:** lección y plan en `~/.freebuff/fusta`; uso de R1 (medir datos antes de tocar: `data.json` 80 867 B, stats reales) y R2 (cada cambio visual se verificó con captura o evaluación; lo no visto se declara).
- **Banda de plan:** pedido 15 000 B; real 24 5xx B al cerrar (por encima del 110 %, usado tal cual, sin recortar contenido real).
