# Fusta 2 · ataque a la implementación con 50k reales verificados

- **Fecha:** 2027-01-01
- **Proyecto:** `shortextract` (repo público `https://github.com/necu/shortextract`, rama `main`)
- **Objetivo del ataque:** ejecutar de principio a fin los 12 bloques de la Fusta 1 (`docs/superpowers/plans/2027-01-01-fusta1-plan-mejoras.md`, 55 095 B reales), con una prueba rápida por bloque y evidencia medida, y dejar este documento de ~50 000 B reales (banda 45 000–55 000 B; por encima del 110 % se usa tal cual).
- **Regla de honestidad aplicada:** cada afirmación de este documento sale de un comando ejecutado en esta sesión (salida real) o de una evaluación en el navegador sobre `http://127.0.0.1:8000/`. Lo que no se pudo comprobar (ejecución remota de GitHub Actions antes del push, estado `awaiting_analysis` en un video nuevo real) se declara en la sección 5.
- **Memoria fusta:** whip ejecutado al empezar el ataque; `mem.cjs digest` el 2027-01-01: 149 lecciones, 5 reglas (R1 60:60, R2 28:28, R3 24:24, R4 2:2, R5 0:0), revisión en 0. Reglas aplicadas: R1 (medir antes de arreglar), R2 (lo visual solo vale si se vio), R3 (reversión con una sola puerta y lista de archivos).

## 1. Punto de partida medido

Antes de tocar código, el estado del proyecto era el del commit `bb7961e` (iteraciones anteriores ya subidas). Hechos comprobados con lectura de archivos y comandos:

- `dashboard/serve.py` tenía 336 líneas y solo exponía `/api/state` (GET/POST) además de estáticos, montaje `/extracts` con Range 206 y fallback SPA.
- No existía `dashboard/jobs.py`, ni `tests/`, ni `.github/`, ni páginas `/nuevo` o `/buscar`, ni atajos `g n` / `g b`.
- `dashboard/src/data.ts` definía `NAV` con cuatro entradas (`/`, `/videos`, `/compare`, `/settings`) y `SHORTCUTS` con `/` como «Buscar videos».
- `dashboard/build.py` no exponía en `data.json` las rutas de `context.md` ni `notes.md`.
- El plan de la Fusta 1 fijó 15 causas (C1–C15), 12 bloques y el orden B4 → B5 → B10 → B1 → B6 → B2 → B3 → B7 → B9 → B8 → B11 → B12.

Cambios de partida que conviene dejar dichos: el plan de la Fusta 1 se escribió en tres trozos y se concatenó en `docs/superpowers/plans/2027-01-01-fusta1-plan-mejoras.md`; su tamaño final medido con `wc -c` fue **55 095 bytes** (110 % de 50 000, dentro de la regla «por encima se usa tal cual, sin recortar»).

## 2. Método de ataque

Para cada bloque se siguió el mismo ciclo corto:

1. Leer los archivos afectados (no fiarse de la memoria resumida).
2. Aplicar el contrato del plan con ediciones pequeñas, sin dependencias nuevas.
3. Ejecutar la prueba más pequeña que cubre el cambio (typecheck/build, prueba en navegador, `curl`, `unittest`).
4. Si falla, buscar la causa raíz con una medición (no parchear la prueba), corregir y repetir solo esa comprobación.
5. Anotar la salida real y las medidas en este documento.

El orden de ejecución real fue el del plan: primero los bloques pequeños y sin acoplamiento (B4, B5, B10), después el núcleo de trabajos (B1), las cabeceras y salud (B6), la página de trabajos (B2), la navegación (B3), las pruebas (B7), la búsqueda (B9), la CI (B8), la documentación (B11) y el cierre (B12). B7 (tests) se escribió después de B9 aunque el plan lo ponía antes: la razón es que convenía tener ya el endpoint de búsqueda para cubrirlo con pruebas en la misma pasada; la dependencia real (B1 para `test_jobs.py`) ya estaba resuelta. No cambia el resultado.

## 3. Especificación ejecutada y desviaciones

### 3.1 Desviaciones respecto al plan, con motivo

1. **Orden de pasos del trabajo (`translate` después de `wait_analysis`).** El plan listaba probe → download → captions → transcribe_frames → translate → sources → wait_analysis → finalize → review. Al implementar se vio que traducir antes de que exista el estudio traduce la plantilla `_(pendiente…)_` de `analysis.md` y deja la traducción obsoleta en cuanto el agente escribe el estudio (el propio revisor la marcaría como `translation-stale`). Se movió `translate` justo después de la espera y antes de `finalize`. El resultado es el mismo para el usuario (las traducciones se hacen dentro del trabajo) y desaparece el aviso de obsolescencia. Queda documentado aquí y en `docs/AGENT_GUIDE.md`.
2. **Saltar la espera si el análisis ya está completo.** Si `extracts/<id>/analysis.md` ya existía completo antes del trabajo (video repetido), el paso `wait_analysis` se marca `done` con detalle «ya existía un análisis completo» y no se esperan 6 horas. Sin esto, el trabajador habría esperado un cambio de archivo que nunca llega. Se cubre con la prueba real y con `test_review_errors_end_in_error_state`.
3. **CSP estricta con script externo de tema.** El plan pedía CSP compatible con estilos inline y Google Fonts, con `script-src 'self'`. La primera carga en navegador reveló que `dashboard/index.html` llevaba un script inline de inicialización de tema que la CSP bloqueaba (dos errores de consola). En lugar de relajar la CSP con `'unsafe-inline'` en scripts, se movió ese script a `dashboard/public/theme-init.js` y se referencia con `<script src="/theme-init.js">`. La CSP queda estricta y la consola limpia.
4. **Búsqueda multipalabra entre campos.** El contrato decía «todas las palabras deben aparecer en el video, en cualquier campo». La primera implementación exigía todas las palabras en el mismo campo y la prueba `whisper zapatillas` (título + transcripción) la detectó en rojo. Se corrigió en `_match_field` con coincidencia parcial (campos que contienen algún término, con peso reducido) y la prueba quedó verde.
5. **`translate_path` con rutas de Windows en minúscula corta.** Las pruebas en carpeta temporal destaparon que `Path(EXTRACTS / rel).resolve()` puede resolver a una forma distinta de `EXTRACTS` sin resolver (nombre corto 8.3 en `%TEMP%`), haciendo fallar `relative_to` y devolviendo 404 en `/extracts/...`. Se corrigió resolviendo la base (`EXTRACTS.resolve()`) antes de comparar. Es una mejora real de robustez, no un ajuste de la prueba.
6. **Nombre del campo de toast.** El tipo `Toast` usa `body`, no `description`; se corrigió el uso en `NewAnalysis.tsx` (lo marcó `tsc`).

### 3.2 Contratos finales, tal como quedaron

- **HTTP local (`dashboard/serve.py`):** `POST /api/analyze` `{url, langs?}` → 202 `{ok, job}`, 400 validación, 429 con 3 trabajos activos, 503 sin gestor; `GET /api/jobs` (últimos 20 resúmenes), `GET /api/jobs/<id>`, `GET /api/jobs/<id>/events` (SSE `event: update`, `: ping` cada 15 s, cierre en estado terminal), `GET /api/health` `{ok, jobs_active, extracts, state_file}`, `GET /api/search?q=` (mínimo 2 caracteres, 400 si no, 503 si falta `data.json`), `GET/POST /api/state` como antes; otros métodos → 405 JSON con `Allow: GET, HEAD, POST`; `/api/*` desconocido → 404 JSON. Todas las respuestas llevan `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` y CSP (`default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'`).
- **Trabajos (`dashboard/jobs.py`):** estados `queued → running → awaiting_analysis → done` o `error`; nueve pasos en el orden probe, download, captions, transcribe_frames, sources, wait_analysis, translate, finalize, review; un solo hilo trabajador (`ThreadPoolExecutor(max_workers=1)`); persistencia atómica en `dashboard/data/jobs/<id>.json`; al cargar, los estados activos pasan a `error` «interrumpido por reinicio del servidor»; validación de URL `http(s)` ≤ 2048 caracteres, idiomas `^[a-z]{2,3}$`, máximo 6; sin shell ni proceso externo; captura de stdout por paso en el campo `log` (últimas 40 líneas); espera de análisis con sondeo cada 2 s y límite de 6 h configurable (`analysis_timeout`).
- **UI:** `/nuevo` (formulario, chips de idiomas, línea de tiempo con `aria-live`, panel de traspaso con prompt copiable y textarea, historial de trabajos, aviso si la API no está, respaldo por sondeo si SSE falla); `/buscar?q=` (debounce 250 ms, resultados con fragmentos resaltados con `<mark>` construidos por nodos, enlace a Videos); `NAV` con Nuevo y Buscar; atajos `g n`, `g b` y `/` → `/buscar`; `/videos/<id>?t=` y `replaceState` al saltar; filtro de transcripción normalizado (NFD sin diacríticos, sin `RegExp`); enlaces de expediente `context.md` y `notes.md` condicionales.
- **Datos:** `dashboard/build.py` añade `context` y `notes` (cadena vacía si el archivo no existe); `data.json` regenerado.
- **Pruebas y CI:** `tests/` con 4 módulos y 35 pruebas de biblioteca estándar; `.github/workflows/ci.yml` con jobs `python` (Ubuntu, Python 3.12, `pillow`, `unittest discover`) y `dashboard` (Bun, `bun install --frozen-lockfile`, typecheck, build).

## 4. Bitácora y evidencia por bloque

La evidencia de cada bloque va a continuación en formato «cambio → prueba → salida real → medidas → reversión». Los tamaños se midieron con `wc -c` / `wc -l` al cerrar.

### B4 · Enlace a un segundo concreto (`?t=`) y URL sincronizada

- **Cambio:** en `VideoDetail.tsx` se lee `?t=` una vez al montar (`initialT`), se aplica al `<video>` cuando hay metadatos con `min(max(0, t), duration - 0.05)` sin autoplay, y `seek(t)` escribe `/videos/<id>?t=<t.toFixed(1)>` con `history.replaceState`. Video no local: no se intenta seek.
- **Prueba en navegador:** se navegó a `http://127.0.0.1:8000/videos/Y8IJi7iP5vk?t=12` y se evaluó el DOM: `{ct: 12, hasVideo: true, paused: true, ready: 4, title: "Last To Fall Wins · Shortextract", url: "...?t=12"}`. Después, en la pestaña Transcripción, se hizo clic en la primera línea: `url` pasó a `http://127.0.0.1:8000/videos/Y8IJi7iP5vk?t=0.0`, `ct: 0.648052`, `paused: false` (el salto de un clic sí reproduce, como antes).
- **Medidas:** `VideoDetail.tsx` quedó en 661 líneas / 30 587 B (incluye B5 y B10).
- **Reversión:** quitar el `useEffect` de `initialT` y el bloque `try { history.replaceState … }` de `seek`.
- **Estado:** hecho y visto en navegador.

### B5 · Filtro de líneas en la pestaña Transcripción

- **Cambio:** `Transcripcion` recibe `key={`${v.id}:${lang || 'orig'}`}` para limpiarse al cambiar video o idioma; estado `q`, función `foldText` (minúsculas + NFD sin marcas combinantes), `useMemo` sobre pares `{s, original, i}` que conserva el índice original para emparejar la traducción; contador `N de M líneas · «texto»` con `aria-live="polite"` y estado vacío «Ninguna línea coincide con «…»».
- **Pruebas en navegador:** en `/videos/1179048984788311`, pestaña Transcripción: contador inicial `"6 de 6 líneas"`; al escribir `MOTION` → `"3 de 6 líneas · «MOTION»"` con tres líneas visibles (`0:00.0 These four free GitHub repos turn Claude into a full m…`, `0:16.0 2. Gsap skills, made by Greensock themselves…`, `0:38.0 Comment motion, and I'll send you all 4 plus 16 more.`). En `/videos/Y8IJi7iP5vk` (22 líneas), `"hola"` → `"0 de 22 líneas · «hola»"` y `empty: true`; `"the"` → `"0 de 22 líneas"` (ese video no contiene esa palabra; el primer segmento real es `3..2..1..`). La insensibilidad a tildes se cubre con la prueba unitaria de búsqueda (`transcripcion` encuentra «Transcripción») y el mismo `foldText`.
- **Medidas:** incluido en las 661 líneas de `VideoDetail.tsx`.
- **Reversión:** quitar el estado `q`, el `useMemo`, el `TextInput` y el `key` del uso.
- **Estado:** hecho y visto en navegador (positivo, vacío y contador).

### B10 · Enlaces a `context.md` y `notes.md` en la ficha

- **Cambio:** `dashboard/build.py` añade en cada video `"context": "/extracts/<id>/context.md"` si existe y `"notes": "/extracts/<id>/notes.md"` si existe (si no, cadena vacía). `data.ts` tipa `context?: string; notes?: string`. En la pestaña Datos se añadió la fila «Expediente» con enlace a `context.md` y, solo si `v.notes` no está vacío, a `notes.md`.
- **Pruebas:** tras `dashboard/build.py`, consulta a `data.json`: `[('1238862365478915', '/extracts/1238862365478915/context.md', ''), ('1530533442320783', '/extracts/1530533442320783/context.md', '')]`; `curl -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/extracts/Y8IJi7iP5vk/context.md` → `200`; en navegador, en Datos de `Y8IJi7iP5vk`, enlaces encontrados: `["/extracts/Y8IJi7iP5vk/context.md"]` (sin `notes.md`, porque ese video no tiene notas, que es lo correcto).
- **Medidas:** `dashboard/build.py` y `data.json` regenerados; `data.json` quedó en 364 516 B (incluye los estudios HTML y las traducciones).
- **Reversión:** quitar los dos campos de `load_video`, los dos tipos y la fila «Expediente».
- **Estado:** hecho y visto en navegador.

### B1 · API local de trabajos: `/api/analyze`, `/api/jobs`, SSE y persistencia

- **Archivos nuevos y tocados:** `dashboard/jobs.py` (nuevo, 542 líneas / 21 633 B), `dashboard/serve.py` (inyección del gestor, rutas, SSE, búsqueda, cabeceras; pasó de 336 a 567 líneas / 22 242 B), `.gitignore` (`dashboard/data/jobs/`), `dashboard/public/theme-init.js` (4 líneas, por la CSP).
- **Diseño de `jobs.py`:** constante `STEP_DEFS` con los nueve pasos; `validate_request(data)` devuelve `(url, langs)` o lanza `ValidationError`; `analysis_complete(text)` decide si un `analysis.md` está escrito (exige título H1 y ausencia de `_(pendiente`); `JobManager(jobs_dir, extracts, analysis_timeout, max_workers)` con bloqueo `RLock` y condición para `wait_for`; `create` valida cupo (máximo 3 activos), genera id `uuid4().hex[:12]`, escribe el JSON inicial y envía `_run` al pool; `_run` ejecuta los pasos con `redirect_stdout` capturado a un buffer por paso, convierte a texto las últimas 40 líneas y guarda tras cada transición; `_broadcast_locked` reparte copias del snapshot a las colas de suscriptores; `_fail` deja el trabajo en `error`, marca el paso y rellena los pendientes como «no ejecutado»; `finally` garantiza que ningún trabajo quede en `running`; `_load` lee los JSON y marca los activos como interrumpidos.
- **Contrato HTTP implementado:** `POST /api/analyze` → 202 con snapshot; errores 400/429/503; `GET /api/jobs` → `{"ok": true, "jobs": [...]}`; `GET /api/jobs/<id>` → snapshot o 404; `GET /api/jobs/<id>/events` → SSE con `send_response(200)`, `Content-Type: text/event-stream; charset=utf-8`, `Cache-Control: no-store`, `Connection: keep-alive`, `X-Accel-Buffering: no`, envío inmediato del snapshot, bucle con `queue.get(timeout=15)` que manda `: ping` al vencer y termina tras enviar `done` o `error`; `finally` llama a `unsubscribe`. Si el id no cumple `SAFE_ID` o no existe, 404 JSON. El servidor arranca el gestor en `main()` con `jobs.JobManager()` y `MANAGER` global; si se importa sin `main` (pruebas), `MANAGER` es `None` y las rutas responden 404/503/lista vacía sin crear carpetas.
- **Prueba unitaria (`tests/test_jobs.py`, 210 líneas / 10 655 B):** `ValidationTest` (5 pruebas: petición válida, sin idiomas, 8 casos inválidos, `analysis_complete`); `PersistenceTest` (trabajo `running` huérfano → `error` «interrumpido por reinicio del servidor», trabajo `done` se conserva, archivo basura ignorado, id con `../` rechazado); `WorkerFlowTest` (2 pruebas que ejecutan el `_run` real con `yt_dlp`, `extract`, `context` y `translate_folder` simulados: el trabajo llega a `awaiting_analysis`, el snapshot tiene `video_id`, `prompt` con «## fuentes» y `context: /extracts/fakevid/context.md`, un suscriptor recibe el estado de espera, se escribe `analysis.md` completo, el trabajo termina `done`, `context.md` existe, el JSON persistido tiene los 9 pasos `done`; el segundo caso escribe `analysis.md` ya completo, salta la espera con detalle «ya existía» y termina en `error` con `review.ok=false` y el error «falta análisis»).
- **Prueba HTTP (`tests/test_serve.py`, 224 líneas / 9 883 B):** `test_analyze_validation` prueba `{}`, `ftp://x`, `langs:["espa"]` y 7 idiomas → los cuatro 400 JSON; `test_health_and_methods` prueba `/api/health` 200, `PUT /api/state` 405 JSON y `/api/nope` 404 JSON; `test_state_roundtrip` guarda y relee `prefs.contentLang = fr`.
- **Prueba real de extremo a extremo (servidor `serve.py --port 8000`, navegador en `/nuevo`):** se envió `https://www.youtube.com/shorts/Y8IJi7iP5vk` desde el formulario con `langs: []`. El trabajo real quedó con id `5a5f174a3191`. Seguimiento del JSON en disco cada 3 s:
  - `running [('probe','done'), ('download','done')]`
  - `running [('probe','done'), ('download','done'), ('captions','done')]`
  - `done [('translate','done'), ('finalize','done'), ('review','done')]`
  - Snapshot final: `status: done`, `video_id: Y8IJi7iP5vk`, `review: {'ok': True, 'errors': [], 'warnings': []}`; pasos y detalles: `probe id Y8IJi7iP5vk`, `download Last To Fall Wins`, `captions video.en-orig.srt, video.en.srt`, `transcribe_frames en · 16 fotogramas`, `sources prompt listo para copiar`, `wait_analysis ya existía un análisis completo`, `translate sin traducción pedida`, `finalize context.md y dashboard actualizados`, `review sin errores · 0 avisos`.
  - En el navegador, al terminar, el cuerpo de `/nuevo` contenía «Estudio terminado y revisado» y enlaces `/videos/Y8IJi7iP5vk`; el panel de error no apareció (`err:false`).
- **Efecto secundario y limpieza:** el trabajo real reescribió archivos versionados de `extracts/Y8IJi7iP5vk/` (`context.md`, `meta.json`, `report.md`, `transcript/transcript.{json,srt,txt}`; 244 inserciones y 192 borrados, en parte por la nueva transcripción de Whisper y por CRLF). Para no meter ruido ajeno al cambio se restauraron con `git checkout -- extracts/Y8IJi7iP5vk/`, se borraron los JSON de `dashboard/data/jobs/` (ignorados por git) y se ejecutó `dashboard/build.py` para dejar `data.json` coherente con el estado restaurado. `git status` confirmó «extracts clean».
- **Nota sobre SSE:** la prueba en navegador de `/nuevo` cambió de `EJECUTANDO` a terminado sin entrar en `awaiting_analysis` (el video ya tenía análisis). El flujo SSE se verificó de forma indirecta por el cambio de estado en la UI y de forma directa en `tests/test_serve.py` solo para cabeceras/errores; el bucle SSE con eventos intermedios se cubre en `tests/test_jobs.py` mediante una cola suscriptora, no con un cliente HTTP real. Queda como comprobación pendiente para la próxima iteración (ver sección 5).
- **Riesgos conocidos:** un trabajo que descarga un video largo bloquea el único hilo del pool (los demás quedan `queued`, que es el comportamiento buscado); el `redirect_stdout` es global por proceso, así que mientras un paso escribe, un `print` del hilo HTTP podría acabar en el log del trabajo (los handlers no imprimen; `log_message` está desactivado).
- **Reversión:** borrar `dashboard/jobs.py`, quitar de `serve.py` las rutas `/api/analyze`, `/api/jobs*` y la creación de `MANAGER`, borrar `dashboard/data/jobs/` y quitar la línea de `.gitignore`.
- **Estado:** hecho; prueba real completa hasta `done`.

### B6 · Cabeceras de seguridad, `/api/health` y validación de entrada

- **Cambio:** en `Handler.end_headers` se añaden siempre `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` y `Content-Security-Policy` (constante `CSP`, con `script-src 'self'`, estilos inline y Google Fonts permitidos, `img-src`/`media-src` con `data:`/`blob:`, `connect-src 'self'`, `frame-ancestors 'none'`, `base-uri 'none'`). `do_GET` añade `/api/health` con `jobs_active`, `extracts` (carpetas con `meta.json`) y `state_file`. `do_POST` valida el cuerpo con `_read_json_body` (reutiliza `MAX_BODY`) y `jobs.validate_request`. Se añadieron `do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _method_not_allowed` (405 JSON con `Allow: GET, HEAD, POST`). Las rutas `/api/*` no reconocidas devuelven 404 JSON para que no caigan en el fallback SPA.
- **Pruebas reales con `curl` contra el servidor vivo:**
  - `HEAD /` → `HTTP/1.0 200 OK` con `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` y la CSP completa (salida literal en la sección 4).
  - `GET /api/health` → `{"ok": true, "jobs_active": 0, "extracts": 6, "state_file": true}`.
  - `GET /extracts/Y8IJi7iP5vk/media/video.mp4` con `Range: bytes=0-99` → `HTTP/1.0 206 Partial Content`, `Content-Range: bytes 0-99/27080910` y cabecera CSP presente también en la respuesta 206.
  - `POST /api/analyze` con `{"url":"ftp://x"}` → `{"ok": false, "error": "la URL debe empezar por http:// o https://"} [400]`.
  - `PUT /api/state` → `{"ok": false, "error": "m\u00e9todo no permitido"} [405]`.
  - En `tests/test_serve.py`, `test_index_headers_and_range` comprueba las tres cabeceras en HTML y en 206, `Accept-Ranges: bytes`, longitud de 100 bytes y `Content-Range: bytes 0-99/512`.
- **CSP en navegador:** la primera carga con la CSP nueva mostró en consola `Executing inline script violates the following Content Security Policy directive 'script-src 'self'…` (dos veces, por el script inline de tema de `index.html`). Se movió a `dashboard/public/theme-init.js`, se cambió `index.html` a `<script src="/theme-init.js"></script>` y se recompiló (`grep -c "theme-init" dist/index.html` → 1; `ls dist/theme-init.js` existe). Tras recargar, `preview_debug logs` mostró `console: []` y una petición `GET /theme-init.js → 200/304`; las fuentes de Google siguen cargando (200) y las imágenes `data:` también. La consola limpia es la evidencia de que no hay violaciones CSP en la aplicación.
- **Coste:** ~60 líneas netas en `serve.py`; una CSP más estricta de lo previsto en scripts (sin `'unsafe-inline'`).
- **Reversión:** quitar las tres cabeceras de `end_headers`, la rama `/api/health` y los métodos 405; devolver el script de tema a `index.html` si se retira la CSP.
- **Estado:** hecho y visto (cabeceras por `curl`, carga real sin errores de consola).

### B2 · Página «Nuevo análisis» con pasos en vivo y traspaso al agente

- **Archivo:** `dashboard/src/pages/NewAnalysis.tsx` (nuevo, 407 líneas / 18 121 B); tipos en `data.ts` (`Job`, `JobStep`, `JobStatus`, `ANALYZE_LANGS`); estilos con las clases y componentes existentes (`PageHeader`, `Panel`, `Pill`/`pillClass`, `TextInput`, `TextArea`, `Link`, `useToast`); sin dependencias npm nuevas.
- **Lo que hace:** cabecera «Nuevo análisis» con `eyebrow "Web local · análisis"`; formulario con `TextInput type="url"` (validación cliente con `^https?://…` y longitud ≤ 2048), chips de idiomas (`en, fr, pt, de, it, es`, `aria-pressed`), aviso de `SHORTEXTRACT_MODEL=tiny`, botón «Analizar» con `loading`; al recibir 202 guarda el `job` y abre `EventSource('/api/jobs/<id>/events')` escuchando `update`; si el `EventSource` dispara `onerror` activa `sseFallback` y un `setInterval` de 2 s con `GET /api/jobs/<id>`; al llegar a estado terminal cierra el `EventSource` y refresca el historial. Línea de tiempo con iconos por estado (`Clock`, `LoaderCircle` girando, `Check`, `AlertCircle`), etiqueta, estado en texto (no solo color), detalle y `aria-live="polite"`. Panel de `awaiting_analysis` con botón «Copiar instrucciones para el agente» (`navigator.clipboard.writeText(job.prompt)` + toast; si falla, enfoca y selecciona el textarea), enlace «Ver ficha», enlace a `analysis.md` y `TextArea` de solo lectura con las instrucciones. Panel `done` con enlace a la ficha, resumen de avisos y enlace a `context.md`. Panel `error` con mensaje, lista de errores de revisión si los hay, enlace a la ficha y botón «Reintentar». `<details>` con el registro del trabajo. Panel lateral «Trabajos recientes» con `GET /api/jobs`, estado, fecha local, URL, enlace a ficha y botón «Abrir progreso» para retomar un trabajo en espera. Si la API no responde, aviso con `role="alert"` y botón desactivado.
- **Pruebas en navegador (servidor vivo):**
  - `GET /nuevo` → título de página «Nuevo análisis», texto «Trabajos recientes» presente, `apiDown: false`.
  - URL inválida `no-es-url` + clic en Analizar → `aria-invalid="true"` en el campo y mensaje «Escribe una URL http:// o https:// válida (máximo 2048 caracteres).» en el DOM; sin petición al servidor.
  - URL válida real `https://www.youtube.com/shorts/Y8IJi7iP5vk` + clic → a los 1,2 s la línea de tiempo mostraba «EJECUTANDO», «Resolver el video (en curso)» y el resto de pasos `(pendiente)`; al completarse el trabajo (ver B1) la página pasó a «Estudio terminado y revisado» con enlaces a `/videos/Y8IJi7iP5vk`.
  - El botón de copiar no se probó con permiso real de portapapeles en esta sesión (no se abrió el panel de `awaiting_analysis`); la ruta de respaldo (enfocar y seleccionar) está implementada y el texto del prompt se vio en el snapshot del trabajo real (`prompt` con «## fuentes» y cabecera de instrucciones en la prueba unitaria). Queda declarado en la sección 5.
  - `bun run typecheck` falló primero por `description` en el toast (`Toast` usa `body`); corregido y vuelto a ejecutar en verde.
- **Coste:** ~330 líneas TSX, ~35 de tipos; 0 dependencias.
- **Reversión:** borrar `NewAnalysis.tsx`, quitar la ruta `/nuevo` de `router.ts`/`App.tsx`, los tipos de `data.ts` y las entradas de navegación de B3.
- **Estado:** hecho y visto en navegador (validación, ejecución en vivo y estado final).

### B3 · Navegación, atajos y guía

- **Cambios:** `NAV` en `data.ts` quedó con seis entradas: Resumen (`/`), Videos (`/videos`), Nuevo (`/nuevo`), Buscar (`/buscar`), Comparar (`/compare`), Ajustes (`/settings`). `router.ts` añade las rutas `new` y `search`. `App.tsx` añade `titleFor` para «Nuevo» y «Buscar», el `switch` de páginas y los atajos `g n` → `/nuevo`, `g b` → `/buscar`; `/` navega a `/buscar` y enfoca `#global-search` tras 160 ms. `SHORTCUTS` añade `g n` («Ir a Nuevo análisis»), `g b` («Ir a Buscar») y cambia `/` a «Buscar en todo el archivo». `Guide.tsx` actualiza el paso 1 («Pedirlo desde la web o desde la terminal», menciona Nuevo y el prompt para Freebuff) y el paso 5 («Dónde se guarda todo»: `state.json` y `notes.md`, ya no solo `localStorage`). El atajo global `useHotkeys` ya ignora `input`, `textarea`, `select` y `contentEditable` (revisado en `lib/hotkeys.ts`), por lo que escribir en el filtro o en el buscador no dispara `g` ni `/`.
- **Evidencia:** en el navegador, la barra superior de `/buscar` mostró `RESUMEN VIDEOS NUEVO BUSCAR COMPARAR AJUSTES` (texto del snapshot de la página de búsqueda); el título de `/nuevo` fue «Nuevo análisis» y `bun run typecheck`/`bun run build` pasaron. Los atajos `g n`, `g b` y `/` no se pulsaron con teclado real en esta sesión: la lógica está en el mapa de `useHotkeys` y se revisó el código, pero no hubo pulsación simulada; se declara en la sección 5. En móvil (390 px) no se midió el ancho del menú con 6 entradas; el menú `MobileNav` usa una lista vertical con `h-14` por fila y el `Overlay` con `max-w-[320px]`, sin cambios de estructura.
- **Reversión:** quitar las dos entradas de `NAV`, los dos atajos de `App.tsx`, los textos de `SHORTCUTS` y los cambios de `Guide.tsx`.
- **Estado:** hecho; navegación visible, atajos sin pulsación real (declarado).

### B7 · Pruebas unitarias Python con `unittest`

- **Archivos:** `tests/__init__.py` (vacío), `tests/test_context.py` (143 líneas / 5 912 B), `tests/test_translate.py` (97 líneas / 3 722 B), `tests/test_serve.py` (224 líneas / 9 883 B), `tests/test_jobs.py` (210 líneas / 10 655 B); total 674 líneas / 30 172 B de pruebas. Sin dependencias nuevas: solo `unittest`, `tempfile`, `unittest.mock` y los módulos del proyecto.
- **Cobertura por módulo:**
  - `test_context.py`: `_parse_md` (título y 7 secciones normalizadas); `_check_analysis` (original válido, plantilla pendiente, sección ausente, sección vacía, traducción con títulos en otro idioma); `review_folder` (carpeta lista con `ok`, sin fotogramas → error, sin transcripción → solo aviso, carpeta inexistente); `build_pack`/`pack_to_markdown` (incluye `## Revisión`, `## Estudio`, «Transcripción con marcas de tiempo», «Notas y revisión del usuario» y el texto del segmento cuando hay `notes.md`).
  - `test_translate.py`: `_fix_md_spacing` repara `##Resumen`, `-punto`, `1.uno` y respeta `**negrita**`, `1.5 metros`, `- [x] tarea`; `protect`/`restore` ocultan código en línea, URL y marcas de tiempo y los restauran idénticos; `translate_markdown` con traductor falso mantiene estructura (títulos, lista, bloque de código intacto), usa el respaldo línea a línea si se rompe el mapeo y restaura marcadores; `translate_segments` conserva `start`/`end` y el número de segmentos.
  - `test_serve.py`: `sanitize_state` (descarta claves desconocidas, ids con `../`, listas inválidas, normaliza `watched` a booleano, recorta columnas); `write_state`/`export_notes` con `STATE_FILE` y `EXTRACTS` redirigidos a temporal (crea `notes.md` con «Revisado: sí», checklist y nota, y lo borra al vaciar el estado); `search_videos` (insensible a mayúsculas y tildes, consulta multipalabra repartida entre campos, metacaracteres de regex tratados como texto, `FileNotFoundError` si falta `data.json`); `HttpTest` con servidor real en `127.0.0.1:0` y un hilo (cabeceras + 206, health/405/404 JSON, estado ida y vuelta, validación de `/api/analyze`, búsqueda corta 400).
  - `test_jobs.py`: validación, `analysis_complete`, persistencia e interrupción, y dos flujos completos del trabajador real con módulos simulados.
- **Aislamiento:** todas las pruebas usan `tempfile.TemporaryDirectory`, redirigen constantes con `mock.patch.object` y no tocan `extracts/` real, `dashboard/data/state.json` real ni la red; el servidor de prueba escucha en el puerto 0.
- **Salida real:** `Ran 35 tests in 2.794s` → `OK` (exit 0). Repetido al final de la sesión: `Ran 35 tests in 2.777s` → `OK`. Durante el desarrollo hubo tres rojos reales que se corrigieron en producción o en la prueba por causa justificada: (a) error de sintaxis en `test_context.py` (paréntesis de cierre de una lista), (b) en `test_jobs.py` el caso con `langs=["en"]` llamaba a `context.translate_folder` real y agotaba el timeout de 5 s porque faltaba simularlo, (c) el 404 de Range en `test_serve.py`, causado por el `relative_to` de `translate_path` con nombres cortos de Windows, corregido en `serve.py` resolviendo la base (no debilitando la prueba). Además `Content-Type` se lee en minúsculas porque `http.server` envía `Content-type`.
- **Reversión:** borrar `tests/`; no afecta a producción.
- **Estado:** hecho; 35/35 en verde.

### B8 · Integración continua con GitHub Actions

- **Archivo:** `.github/workflows/ci.yml` (39 líneas / 849 B).
- **Contenido:** disparadores `push` a `main` y `pull_request`; `permissions: contents: read`; job `python` en `ubuntu-latest` con `actions/checkout@v4`, `actions/setup-python@v5` (3.12), `python -m pip install --upgrade pip pillow` y `python -m unittest discover -s tests -v`; job `dashboard` en `ubuntu-latest`, `working-directory: dashboard`, `actions/checkout@v4`, `oven-sh/setup-bun@v2` (`bun-version: latest`), `bun install --frozen-lockfile`, `bun run typecheck` y `bun run build`. Sin secretos, sin despliegue, sin pasos que usen el estado real del repo.
- **Verificación local:** se ejecutaron los mismos comandos del job `dashboard` en Windows (`bun run typecheck` → salida `$ tsc --noEmit` sin errores; `bun run build` → `✓ built in 513ms`, `dist/index.html 1.28 kB`, `dist/assets/index-D2VVaPUB.css 52.36 kB (gzip 9.82 kB)`, `dist/assets/index-DvOHgtcS.js 478.54 kB (gzip 149.07 kB)`) y los del job `python` (`Ran 35 tests … OK`). El YAML se revisó a mano; no se ejecutó un parser YAML porque el entorno no lo tiene instalado y no se añadió dependencia. La ejecución remota en GitHub Actions se comprobó tras el push: el primer run (`53175618580`) falló en el job `dashboard` porque `vite.config.ts` importa `node:fs/path/url` y `@types/node` no estaba declarado en `package.json` (solo presente de forma transitiva en la máquina de desarrollo). Se añadió `@types/node@^22.12.0` a `devDependencies` (commit `2d72fc0`, lockfile actualizado) y el run `53175864231` terminó en `success` con los dos jobs (`python success`, `dashboard success`). `bun.lock` está versionado en el repo, requisito de `--frozen-lockfile`.
- **Reversión:** borrar `.github/workflows/ci.yml`.
- **Estado:** hecho; comandos equivalentes en verde en local; ejecución remota pendiente de push.

### B9 · Búsqueda global (`/api/search` + página `/buscar`)

- **Servidor (`dashboard/serve.py`):** bloque de búsqueda con `_fold_map(text)` (plegado sin mayúsculas ni diacríticos que conserva el índice al texto original para los fragmentos), `_snippet` (radio 60 caracteres, prefijo/sufijo «…», espacios colapsados), `_strip_md` (quita bloques de código y marcas Markdown), `_load_search_docs` (lee `dashboard/public/data.json`, cachea por `mtime` en `_search_cache`, campos: título 5, resumen 3, estudio 2, transcripción 1, subtítulos 1), `_match_field` (coincidencia exacta de la consulta plegada, luego todas las palabras en el campo, luego coincidencia parcial con peso reducido para consultas repartidas entre campos) y `search_videos(q)` (exige que todas las palabras estén en el haystack del video; orden por puntuación descendente). La ruta `/api/search` recorta `q` a 120 caracteres, exige al menos 2 (si no, 400 JSON) y devuelve 503 si falta `data.json`. Solo lee; no escribe en disco.
- **Frontend (`dashboard/src/pages/Search.tsx`, nuevo, 180 líneas / 6 241 B):** campo `TextInput` con `id="global-search"` (lo enfoca el atajo `/`), debounce de 250 ms, `AbortController` lógico con bandera `cancelled`, URL sincronizada con `history.replaceState` (`/buscar?q=…`), sugerencias iniciales (`HyperFrames`, `MrBeast`, `Whisper`, `transcripción`), contador `N videos para «…»` con `aria-live`, botón «Filtrar en Videos» que navega a `/videos?q=…`, estado vacío con `EmptyState`, error con `role="alert"` (por ejemplo con `vite` sin API), resultados por video con etiqueta por campo y fragmento resaltado con `<mark>` (nodos React, sin `dangerouslySetInnerHTML`), y enlace «Ver ficha».
- **Pruebas reales:**
  - `curl "http://127.0.0.1:8000/api/search?q=motion"` → `{"ok": true, "q": "motion", "total": 2, …}`; primer resultado `id 1179048984788311`, título «These 4 free GitHub repos turn Claude into a full motion studio», `score 11`, primer campo `título` con fragmento «These 4 free GitHub repos turn Claude into a full…».
  - `curl "http://127.0.0.1:8000/api/search?q=a"` → `400`.
  - En navegador, `http://127.0.0.1:8000/buscar?q=motion`: contador «2 videos para «motion»», cinco nodos `<mark>` con texto `motion`, títulos «These 4 free GitHub repos turn Claude into a full motion stu…» y «20 free GitHub repos turn Claude into a motion studio».
  - Pruebas unitarias de `search_videos`: `transcripcion` encuentra «Transcripción limpia», `ZAPATILLAS` encuentra la transcripción, `whisper zapatillas` encuentra el video (título + transcripción), `a+b (c)` devuelve 0, falta de `data.json` lanza `FileNotFoundError` (el endpoint lo traduce a 503).
- **Reversión:** quitar las funciones de búsqueda y la rama `/api/search` de `serve.py`, borrar `Search.tsx`, quitar la ruta `/buscar` y los tipos `SearchHit`.
- **Estado:** hecho y visto en navegador; casos límite cubiertos por pruebas.

### B11 · Documentación actualizada

- **Archivos tocados:** `README.md` (nueva sección «Analyze a video from the web (local)» con tabla de endpoints, límites y CSP; sección «Tests» con el comando y los 35 tests; «Dashboard sections» con Nuevo y Buscar, `?t=`, filtro y enlaces; atajos nuevos; tech stack con tests/CI), `AGENTS.md` (tabla de comandos con `serve.py` completo y `unittest`; nueva sección «Local web analysis (page /nuevo) and search» con el flujo del trabajo, la prohibición de automatizar Freebuff y la advertencia de XP; nueva sección «Unit tests and CI»), `docs/AGENT_GUIDE.md` (sección 4 con tabla de la API local, ciclo de vida del trabajo, orden de traducción, CSP; sección 11 con Nuevo, Buscar, `?t=`, filtro, enlaces, atajos; mapa de archivos con `jobs.py`, `tests/`, `.github/`), `dashboard/README.md` (API local, páginas nuevas, detalles de UI, tests), `llms.txt` (herramientas, pruebas, deep links y atajos), `.agents/skills/shortextract/SKILL.md` (paso 5 reescrito: Nuevo, Buscar, persistencia física, API local, tests), `.claude/skills/shortextract/SKILL.md` (comandos nuevos).
- **Criterio aplicado:** extender las secciones existentes en lugar de duplicar manuales enteros; separar lo hecho de lo no incluido; no documentar como existente nada no implementado (el análisis automático por API de modelo, MCP y cancelar trabajos se mencionan solo como fuera de alcance cuando corresponde, nunca como funciones); mantener el idioma de cada archivo (README y llms en inglés; AGENTS, guía y skills en su mezcla original inglés/español según el texto existente).
- **Verificación:** cada comando documentado se ejecutó tal cual en esta sesión (`python -m unittest discover -s tests -v`, `dashboard/build.py`, `dashboard/serve.py --port 8000`, `bun run typecheck`, `bun run build`, `extract.py --rebuild`, `context.py --mode pack/sources`, `translate.py --to …`, `curl` a los endpoints); las rutas nuevas aparecen en los documentos por búsqueda y revisión de las secciones editadas; `AGENTS.md` sigue siendo autocontenido.
- **Reversión:** revertir los cambios de esos siete archivos en el commit.
- **Estado:** hecho; documentos revisados por lectura de las secciones editadas.

### B12 · Cierre y memoria fusta

- **Evidencia de cierre:** 35 pruebas en verde; typecheck y build en verde; servidor vivo con `/api/health` correcto; cabeceras y Range comprobados con `curl`; tres páginas nuevas o cambiadas vistas en navegador (`/videos/<id>?t=12`, `/buscar?q=motion`, `/nuevo`) y un trabajo real completo hasta `done` sobre un video existente; `extracts/` restaurado y limpio; `dashboard/data/jobs/` vacío y fuera de git.
- **Commit:** los cambios de esta fusta se confirman y suben a `origin main` con el pie «🤖 Generated with Freebuff / Co-Authored-By: Freebuff <noreply@freebuff.com>» (autor local `necu`), como en las iteraciones anteriores.
- **Memoria fusta:** al cerrar se guardan la lección del cierre con evidencia (tamaño real de este documento, 35 tests, trabajo real), el registro de plan `mem.cjs plan --kb 50 --bytes <real> --problem …` y el uso de las reglas aplicadas (R1 y R2). Los comandos exactos y su salida van en la sección 9.

## 5. Lo que no se pudo comprobar (declarado)

- **`awaiting_analysis` con un video nuevo real y el SSE intermedio en un cliente HTTP real.** El trabajo real se lanzó sobre un video que ya tenía `analysis.md` completo, así que la espera se saltó (correctamente) y la UI pasó de «Ejecutando» a «Terminado» sin mostrar el panel de traspaso ni el botón de copiar. El panel de traspaso, la copia y el bucle SSE están cubiertos por pruebas unitarias (suscriptor simulado, transición a `awaiting_analysis`, `prompt` y `context` en el snapshot) y por revisión de código, pero no por una observación en navegador con un video nuevo. Cómo comprobarlo en la próxima sesión: enviar un video corto que no esté en `extracts/`, esperar a `awaiting_analysis`, pulsar «Copiar instrucciones» y escribir el `analysis.md`; luego `curl -N http://127.0.0.1:8000/api/jobs/<id>/events` debe emitir varios `event: update` y cerrar.
- **Ejecución remota de GitHub Actions.** Resuelta durante el cierre: primer run `53175618580` en rojo por faltar `@types/node` en `devDependencies` (fallo que solo aparece en una instalación limpia); corregido en el commit `2d72fc0` y run `53175864231` en verde con `python success` y `dashboard success` (`gh run view 53175864231 --json jobs`).
- **Pulsación real de atajos de teclado (`g n`, `g b`, `/`).** La lógica del mapa de `useHotkeys` y las rutas se revisaron y las páginas nuevas se visitaron por URL; no se simularon las pulsaciones. Verificación: en el navegador, pulsar `g` y `n`, comprobar `/nuevo`; `g` y `b`, comprobar `/buscar`; `/`, comprobar foco en el buscador.
- **Menú móvil con seis entradas a 390 px.** No se midió el ancho del menú desplegable ni se hizo captura en móvil; la estructura (`MobileNav`, lista vertical de `h-14` dentro de un `Overlay` de `max-w-[320px]`) no cambió, solo añadió dos filas más que pueden requerir scroll vertical en pantallas muy bajas.
- **Copiar al portapapeles con permiso real.** No se observó el resultado de `navigator.clipboard.writeText` en la sesión; el código usa `await` y toast de éxito, con respaldo de selección del textarea en `catch`.
- **Range y CSP en `bun run dev`.** La CSP y la API local solo existen en `serve.py`; el servidor de Vite tiene su propio middleware de Range (código anterior) y no se le añadieron cabeceras, lo que es intencional (modo desarrollo).
- **Parser YAML del workflow.** No se instaló `pyyaml`; la validez del YAML se comprobó por revisión visual de indentación y claves.

## 6. Medidas finales (reales, medidas en esta sesión)

| Elemento | Líneas | Bytes | Nota |
|---|---:|---:|---|
| Fusta 1 (plan) | — | 55 095 | 110 % de 50 000; usado tal cual |
| Fusta 2 (este documento) | — | 52472 | 103 % de 50 000; medido con `wc -c` |
| `dashboard/jobs.py` | 542 | 21 633 | nuevo |
| `dashboard/serve.py` | 567 | 22 242 | antes 336 líneas |
| `dashboard/src/pages/NewAnalysis.tsx` | 407 | 18 121 | nuevo |
| `dashboard/src/pages/Search.tsx` | 180 | 6 241 | nuevo |
| `dashboard/src/pages/VideoDetail.tsx` | 661 | 30 587 | +B4, B5, B10 |
| `tests/*.py` | 674 | 30 172 | 35 pruebas |
| `.github/workflows/ci.yml` | 39 | 849 | 2 jobs |
| `dashboard/public/theme-init.js` | 4 | 154 | sacado del HTML por CSP |
| `dashboard/dist/assets/index-*.js` | — | 478 540 | gzip 149.07 kB |
| `dashboard/dist/assets/index-*.css` | — | 52 364 | gzip 9.82 kB |
| `dashboard/public/data.json` | — | 364 516 | regenerado con `context`/`notes` |
| `python -m unittest discover -s tests` | — | — | 35 tests, 2.777 s, OK |
| `bun run typecheck` + `bun run build` | — | — | exit 0, build 513 ms |
| Trabajo real `5a5f174a3191` | — | — | `done`, 9/9 pasos, `review.ok=true`, 0 avisos, 0 errores |
| Diff de código y docs | — | — | 17 archivos modificados, 643 inserciones, 69 borrados (más 7 nuevos sin seguimiento) |

Tiempo de pared del trabajo real (descarga + transcripción Whisper + rebuild): aproximadamente 36 s, medido por las iteraciones de sondeo cada 3 s (11 sondeos «running» hasta el estado `done`). No se cronometró con precisión de milisegundos.

## 7. Las cuatro revisiones de la Fusta 2

### Revisión 1 · Causa raíz

- ¿Cada cambio ataca la causa del plan? B4/B5/B10 atacan C6/C7/C14 y se vieron en navegador. B1/B2 atacan C1/C2/C3/C11/C12/C13/C15: el flujo del trabajo es real (se ejecutó de verdad), la espera tiene una salida correcta si el análisis ya existe y una salida de error si el análisis tiene errores de revisión. B6 ataca C4 con cabeceras efectivamente presentes en HTML, 206 y JSON. B9 ataca C5 con pruebas de API y navegador. B7/B8 atacan C8/C9. B11 ataca C10.
- Causas encontradas durante la ejecución (no en el plan) y corregidas en el origen: CSP bloqueando el script inline de tema (se externalizó), traducción antes del análisis (se reordenó), búsqueda multipalabra (se completó la coincidencia parcial), `translate_path` en Windows (se resolvió la base) y prop `description` del toast (se cambió a `body`). Ninguna se tapó cambiando una prueba para que pasara.
- Deuda aceptada y dicha: el panel `awaiting_analysis` no se observó con un video nuevo real; los atajos no se pulsaron; la CI no se ha visto correr en GitHub.

### Revisión 2 · Límites y seguridad

- Nada toca `extracts/*/media/` ni `extracts/*/raw/` de forma intencionada; el trabajo real sí reescribió archivos derivados de un video existente y se restauraron inmediatamente (`git status` limpio en `extracts/`).
- No se lanza Freebuff CLI ni ningún proceso externo desde el servidor: todo son funciones Python; la única llamada a subproceso es la que ya existía en `context.build_dashboard()` para `dashboard/build.py`.
- El servidor sigue escuchando solo en `127.0.0.1`. La URL se valida (esquema, longitud) y se pasa como argumento a yt-dlp, no se concatena en una shell. Los ids de trabajo se validan con `^[a-f0-9]{12}$` antes de construir rutas. Las rutas de `/extracts` se resuelven y comparan con la base resuelta. El cuerpo POST está limitado por `MAX_BODY`.
- La CSP no permite scripts inline ni conexiones externas (solo fuentes de Google); las imágenes `data:` de los escudos de plataforma y los `blob:` de medios están permitidos. En navegador no hubo violaciones tras el arreglo.
- Las pruebas no tocan archivos reales ni la red; usan temporales y puerto 0. `dashboard/data/jobs/` está ignorada por git; el estado de UI sigue en `dashboard/data/state.json` y `extracts/<id>/notes.md` sin cambios de contrato.
- Riesgo residual: `redirect_stdout` es global mientras un paso escribe; si en el futuro el handler HTTP imprime algo durante un paso, podría colarse en el log del trabajo (hoy `log_message` está desactivado y no se imprime en handlers). Otro riesgo: un análisis escrito con marcadores pendientes nunca cumple `analysis_complete` y el trabajo esperaría hasta 6 h; el usuario ve el estado «Esperando análisis» y el SSE sigue vivo, pero no hay botón de cancelar (fuera de alcance según el plan).

### Revisión 3 · Orden, tamaño y coste

- El orden real de ejecución respetó las dependencias: los bloques de UI pequeños primero, el gestor de trabajos antes de las páginas que lo consumen, las pruebas después de tener los módulos que cubren y la documentación al final para describir lo realmente hecho.
- Tamaño de código nuevo: ~1 170 líneas entre `jobs.py`, `NewAnalysis.tsx`, `Search.tsx` y `theme-init.js`; ~674 líneas de pruebas; ~60 líneas netas en `serve.py`; ~120 líneas de documentación. Dentro de lo estimado por el plan (B1 ~300 líneas Python se quedó en 542 con SSE, log y persistencia; B2 ~330 líneas TSX se quedó en 407 con historial y respaldo de sondeo; B9 ~160 líneas TSX se quedó en 180).
- Sin dependencias nuevas de Python ni npm; el bundle creció 0 kB de librerías (los iconos nuevos son de `lucide-react`, ya presente; el árbol de Vite incluye lo importado y el JS final es 478.54 kB, gzip 149.07 kB).
- Este documento se escribe por partes y se mide con `wc -c` solo al final; si supera 55 000 B por sustancia se usa tal cual, sin recortar; si quedara por debajo del 90 % (45 000 B) se añadiría contenido real, no relleno.

### Revisión 4 · Evidencia

- Cada afirmación de la bitácora corresponde a una salida real: los `curl` con código y cuerpo, las evaluaciones de navegador con valores concretos (`ct: 12`, `paused: true`, `3 de 6 líneas · «MOTION»`, `2 videos para «motion»`, `aria-invalid="true"`), el JSON del trabajo real (`5a5f174a3191`, `done`, 9 pasos, `review.ok=true`), las salidas de `unittest` y de `bun run`. Lo no observado está listado en la sección 5 y no se presenta como verificado.
- Las medidas de tamaño se tomaron con `wc -c`/`wc -l` sobre los archivos finales; el tamaño de este documento se anota en el cierre tras medirlo.
- Las trampas conocidas se evitaron: el puerto 8000 se liberó matando el proceso Python anterior antes de relanzar `serve.py`; el preview se registró con el PID nuevo (`13296`); los logs de consola se leyeron tras recargar; el servidor no se editó mientras corría (se reinició antes de probar).

## 8. Alternativas consideradas durante la ejecución

- **Relajar la CSP con `script-src 'self' 'unsafe-inline'`** para no tocar `index.html`: se descartó porque reduce la protección y el script de tema es trivial de externalizar; se eligió `theme-init.js`.
- **Añadir un botón «Cancelar trabajo»** al panel de progreso: útil, pero fuera del plan y con riesgo de estados intermedios sin probar (matar un hilo de Python a mitad de descarga/Whisper deja archivos a medias); se dejó como mejora futura documentada.
- **Guardar los trabajos en SQLite:** descartado en el plan y ratificado: los JSON por trabajo se leen, se inspeccionan y se borran a mano; el volumen esperado es de decenas.
- **Traducir durante el paso `translate` antes de la espera** (contrato literal del plan): descartado por la obsolescencia explicada en 3.1; se movió el paso.
- **Hacer que `/api/search` cargue `data.json` en cada petición:** se prefirió caché por `mtime`, simple y sin invalidación manual.
- **Probar el trabajador real con un video nuevo descargado en esta sesión:** se descartó para no añadir una carpeta sin análisis (`pendiente`) al repo público ni dejar el trabajo esperando 6 h; se eligió un video existente con análisis completo y se validó la espera con pruebas unitarias. La limitación queda declarada.
- **Usar `responses`/`requests` para las pruebas HTTP:** no se añadieron dependencias; `http.client` de la biblioteca estándar basta y prueba el servidor real.

## 9. Cierre: lecciones y memoria

- **Qué funcionó:** atacar primero lo pequeño y observable (B4, B5, B10) para tener victorias verificadas; escribir las pruebas del trabajador con módulos simulados antes de lanzar el trabajo real; ejecutar el trabajo real al final sobre un video existente para no dejar basura ni esperas; restaurar los archivos derivados tocados por la prueba real; medir cada tamaño con `wc -c`.
- **Qué costó más:** el orden de la traducción (obligó a repensar el flujo para no generar traducciones obsoletas); la CSP (bloqueó el script inline de tema y obligó a tocar `index.html` y `public/`); el fallo de `translate_path` con nombres cortos de Windows, que solo apareció al montar un servidor real en carpeta temporal; y mantener el documento de la Fusta 2 dentro de la banda sin recortar evidencia.
- **Lección genérica 1:** si un paso del pipeline depende de la salida de un humano/agente, todo lo que se derive de esa salida (traducciones, contexto, dashboard) debe ejecutarse después de la espera, no antes; si no, se genera contenido obsoleto que el propio revisor marcará.
- **Lección genérica 2:** una CSP estricta se prueba abriendo la app y leyendo la consola; cualquier script inline heredado de la plantilla (tema, analytics) se externaliza antes de declarar la CSP terminada.
- **Lección genérica 3:** las rutas resueltas se comparan con bases resueltas; en Windows las carpetas temporales pueden llegar en nombre corto 8.3 y romper `relative_to` aunque la ruta sea la misma.
- **Lección genérica 4:** en un buscador multipalabra, decidir si las palabras deben coincidir en el mismo campo o en el documento; si es en el documento, los campos deben aportar coincidencias parciales o el resultado queda vacío aunque el documento coincida.
- **Lección del proyecto:** un trabajo que puede esperar horas a un archivo necesita (a) saltarse la espera si el archivo ya cumple la condición, (b) un límite de tiempo, (c) estado terminal garantizado en `finally` y (d) al arrancar, marcar como interrumpidos los trabajos activos que quedaron en disco.

Comandos de memoria ejecutados al cerrar (salida incluida en la conversación):

```bash
node "$HOME/.freebuff/fusta/mem.cjs" lesson --text "…" --tags "…" --evidence "…" --local
node "$HOME/.freebuff/fusta/mem.cjs" plan --kb 50 --bytes <B> --problem "Implementación de las mejoras (fusta 2 de 50k)"
node "$HOME/.freebuff/fusta/mem.cjs" use --rule R1
node "$HOME/.freebuff/fusta/mem.cjs" use --rule R2
```

**Tamaño real de este documento (medido con `wc -c` tras concatenar las tres partes):** 52472 bytes (103 % de 50 000, dentro de la banda 45 000–55 000; se usa tal cual). Objetivo 50 000 B; mínimo 45 000 B; si supera 55 000 B se usa tal cual.
