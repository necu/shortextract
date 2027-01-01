# Fusta 1 · Plan de mejoras y nuevas funcionalidades de shortextract

- **Problema:** shortextract ya extrae, traduce, revisa y muestra los videos, pero todavía no tiene una vía directa desde la web para pedir un análisis nuevo con pasos visibles, ni búsqueda global, ni enlaces a un segundo concreto, ni pruebas/CI que protejan los cambios; además el contrato de agente debe seguir creciendo sin romper lo existente.
- **KB pedidos:** 50 KB (objetivo medido con `wc -c`; banda mínima 45 000 B = 90 %; por encima del 110 % se usa tal cual, sin recortar).
- **Modo:** ataque continúa de principio a fin, sin aprobación intermedia (el usuario pidió atacar el plan y después atacar la implementación con sendas fustas de 50k reales verificados).
- **Prohibiciones:** no tocar la media descargada (`extracts/*/media/`, `extracts/*/raw/`); no inventar datos; no salir del proyecto; no usar ni embeber credenciales de Freebuff; no automatizar el CLI de Freebuff (sus términos exigen presencia humana y prohíben bots/scripts); no romper el modo agente (`context.py`, `AGENTS.md`) ni el estado en archivos (`state.json`, `notes.md`); no subir `.venv`, `node_modules`, `dist` ni secretos.
- **Fecha:** 2027-01-01.
- **Estado del repo al empezar:** rama `main`, último commit `bb7961e` ("Fix video seeking from transcript, subtitles and frames"), 6 videos en `extracts/` con `analysis.md`, `context.md` y traducciones `en/es/fr/pt`, servidor local en `http://127.0.0.1:8000/` servido por `dashboard/serve.py`, dashboard React 19 + Vite 8 + Tailwind 4, `translate.py` con Google/MyMemory, `context.py` con revisión y paquete de contexto, sin tests automáticos ni CI.

## 1. Diagnóstico

**Síntoma que origina este plan.** Un usuario que abre la web solo puede *consultar* lo que ya existe: no hay ningún formulario que pida «analiza este link». Para analizar un video nuevo tiene que abrir una terminal, ejecutar tres o cuatro comandos (`context.py --mode sources`, escribir `analysis.md` con un agente, `context.py --mode pack`), volver a la web y recargar. El flujo funciona y está documentado para agentes, pero no es una experiencia web: no hay campo de URL, no se ven los pasos del proceso, no se puede copiar el prompt para el agente desde la propia página y no hay forma de saber si un trabajo está en marcha.

**Causa raíz (en una frase).** El proyecto tiene el motor (`extract.py`, `translate.py`, `context.py`) y la vitrina (`dashboard/`), pero le falta una capa de orquestación HTTP local que convierta la web en un cliente de ese motor, con trabajos persistentes, progreso en vivo y un traspaso explícito al agente para el único paso que exige criterio (el estudio); a eso se suman tres huecos de producto y calidad: búsqueda, enlaces a instantes y red de seguridad (tests + CI).

**Descartes.** Se descartó lanzar Freebuff CLI en segundo plano desde el servidor: la versión instalada (0.2.39) no tiene modo headless (`--help` solo muestra `login`, `doctor`, `--continue`, `--cwd`, `--trust-agents`) y los términos de uso prohíben operar el producto con bots, scripts o agentes autónomos («una persona debe iniciar cada sesión y permanecer presente»). Se descartó también exponer el servidor en `0.0.0.0` o publicar el formulario en una URL pública: cualquiera podría consumir la CPU del dueño o usar su cuota; el servidor debe seguir escuchando solo en `127.0.0.1`. Se descartó mover el pipeline a la nube (GitHub Actions o servidor): añade complejidad, secretos y minutos de cómputo, y no es necesario para el objetivo de esta iteración. Se descartó un editor de `analysis.md` dentro de la web: el estudio lo escribe un agente y duplicarlo en el navegador crearía dos fuentes de verdad. Se descartó un proveedor de modelo de pago o gratuito por API para el análisis automático: queda como fase posterior, con clave local nunca versionada; esta iteración deja el hueco preparado pero no lo activa.

**Qué significa «listo» al terminar esta iteración.** Desde la web se pega una URL, se pulsa «Analizar», se ven los pasos en directo (descarga, subtítulos, transcripción, fotogramas, traducción, revisión), el trabajo queda en pausa con el prompt listo para copiar y abrir en Freebuff; cuando el agente escribe `analysis.md`, el servidor lo detecta, finaliza el paquete y la web muestra el enlace a la ficha. Además: búsqueda global de texto en títulos, estudios y transcripciones; enlaces `?t=12` que abren la ficha en ese segundo; filtro de líneas en la pestaña Transcripción; pruebas unitarias Python y CI de GitHub Actions; cabeceras de seguridad y `/api/health`; documentación y capturas actualizadas. Todo con pruebas ejecutadas y evidencia anotada.

## 2. Causas

Cada causa lleva evidencia observada en el repo, prueba que la confirma o falsa, efecto, coste de arreglo y riesgo.

### C1. No existe capa de trabajos: la web no puede pedir un análisis nuevo (confirmada)
- **Evidencia:** `dashboard/serve.py` solo implementa `GET/POST /api/state` además de servir `dist/` y `/extracts/`. No hay ningún endpoint que reciba una URL. `context.py` es solo CLI. En `dashboard/src/data.ts` las rutas `NAV` son `/`, `/videos`, `/compare`, `/settings`; no existe `/nuevo`.
- **Prueba:** `grep -n "api/" dashboard/serve.py` devuelve únicamente `/api/state`; `preview` de `/nuevo` cae en el fallback SPA y muestra «No existe esa página».
- **Efecto:** el usuario no tiene forma directa de iniciar un análisis desde la web; depende de la terminal y del agente.
- **Coste:** medio (nuevo módulo de trabajos + endpoints + página).
- **Riesgo:** medio (procesos largos, concurrencia, seguridad local).

### C2. Los procesos largos no reportan progreso a la web (confirmada)
- **Evidencia:** `extract.py` imprime progreso por `print(..., flush=True)` a la salida estándar; no emite eventos estructurados. `context.py --mode pack` redirige esa salida a `stderr`. El frontend no tiene ningún `EventSource` ni consumo de streaming.
- **Prueba:** al ejecutar `context.py <id> --mode pack`, `stderr` recibe `[id] rebuilt -> ...`, pero ese texto muere en la terminal.
- **Efecto:** aunque existiera un botón, el usuario no vería «qué está pasando» ni podría distinguir una descarga lenta de un fallo de Whisper.
- **Coste:** medio (eventos por SSE y un log por trabajo).
- **Riesgo:** bajo (SSE es unidireccional y sencillo; el servidor es `ThreadingHTTPServer`).

### C3. El paso que exige criterio (el estudio) no tiene traspaso explícito al agente (confirmada)
- **Evidencia:** `context.py --mode sources` imprime el material y las reglas, pero solo por terminal. La web no muestra ese paquete ni un prompt listo para copiar. El `analysis.md` pendiente deja el paquete con `review.status = needs-work`.
- **Prueba:** tras `context.py "<url>" --mode sources`, el paquete existe solo como texto de consola; ninguna página lo enlaza.
- **Efecto:** un usuario web tendría que descubrir por su cuenta qué pegar en Freebuff y con qué reglas; el proceso se percibe inacabado.
- **Coste:** bajo (reutilizar `context.py sources` y `build_pack`).
- **Riesgo:** bajo (el traspaso es copiar/pegar; no automatiza nada prohibido).

### C4. El servidor no tiene cabeceras de seguridad ni endpoint de salud (confirmada)
- **Evidencia:** las respuestas de `dashboard/serve.py` no llevan `X-Content-Type-Options`, `Referrer-Policy` ni `Content-Security-Policy`; no existe `/api/health`. El servidor usa `ThreadingHTTPServer` escuchando en `127.0.0.1` (correcto).
- **Prueba:** `curl -sI http://127.0.0.1:8000/` no muestra ninguna de esas cabeceras.
- **Efecto:** una web local que ahora aceptará entradas (URL) y abrirá trabajos debe endurecer cabeceras y ofrecer una comprobación rápida de vida.
- **Coste:** bajo.
- **Riesgo:** bajo si la CSP permite `'unsafe-inline'` para estilos (React inyecta estilos) y `fonts.googleapis.com/fonts.gstatic.com` para las fuentes.

### C5. La búsqueda no existe: el conocimiento acumulado es difícil de reencontrar (confirmada)
- **Evidencia:** `dashboard/src/pages/Videos.tsx` filtra por título/autor con el buscador de la tabla, pero no busca en `summary`, `sections[].raw` ni en `transcript[].text`; comparativa y resumen no buscan texto. `data.json` ya contiene todo el texto necesario (estudios y transcripciones) sin índice inverso.
- **Prueba:** buscar «HyperFrames» en `/videos` no encuentra el video si no está en el título; abrir el estudio de cada video es la única vía.
- **Efecto:** con 6 videos se nota poco; con 30 se pierde el valor del archivo.
- **Coste:** medio (endpoint `/api/search` con índice en memoria sobre `data.json`, página de resultados).
- **Riesgo:** bajo (solo lectura; sin dependencias externas).

### C6. No hay enlaces a un segundo concreto ni sincronización con la URL (confirmada)
- **Evidencia:** `VideoDetail.tsx` mantiene `activeT` en estado local y no lee parámetros de la URL; `router.ts` solo expone la ruta. Al pulsar una línea se mueve `currentTime`, pero la barra de direcciones no cambia y al abrir `?t=12` no se hace nada.
- **Prueba:** `preview` a `/videos/Y8IJi7iP5vk?t=12` deja el reproductor en 0.
- **Efecto:** no se puede compartir «mira este segundo» ni volver a un punto tras recargar; el paquete de contexto contiene marcas de tiempo que no son clicables fuera de la ficha.
- **Coste:** bajo (leer `t` al cargar, `history.replaceState` al saltar).
- **Riesgo:** bajo (solo UI; el router debe tolerar la query).

### C7. La transcripción no se puede filtrar (confirmada)
- **Evidencia:** `Transcripcion` renderiza todas las líneas; en videos de 60 s hay 20–24 segmentos y en un podcast corto habría cientos. No hay campo de búsqueda local.
- **Prueba:** `VideoDetail.tsx` no tiene ningún `input` en la pestaña Transcripción.
- **Efecto:** encontrar una palabra en un video largo obliga a recorrer a mano.
- **Coste:** bajo (filtro cliente con `useMemo`; mantener `activeT` y las marcas de tiempo).
- **Riesgo:** bajo (filtrar no debe cambiar el índice usado para la línea original de las traducciones).

### C8. No hay pruebas automáticas Python: cada cambio se valida a mano (confirmada)
- **Evidencia:** el repo no tiene carpeta `tests/`; `requirements.txt` no incluye framework de test y la validación de `context.py`, `translate.py` y `serve.py` se ha hecho con ejecuciones manuales y evaluaciones en navegador.
- **Prueba:** `ls tests` falla; no hay `pytest.ini` ni `unittest` en el historial.
- **Efecto:** funciones puras con lógica delicada (revisión, saneado de estado, exportación de notas, corrección de marcas Markdown, rangos HTTP) pueden romperse sin aviso.
- **Coste:** medio (escribir 15–20 pruebas con `unittest`, sin dependencias nuevas).
- **Riesgo:** bajo.

### C9. No hay integración continua: la rama `main` no se verifica sola (confirmada)
- **Evidencia:** no existe `.github/workflows/`; cada push se ha validado a mano con `bun run typecheck`, `bun run build` y ejecuciones Python.
- **Prueba:** `ls .github` no existe en el repo.
- **Efecto:** cualquier cambio futuro (propio o de un tercero) puede entrar roto; el README presume de calidad sin un semáforo automático.
- **Coste:** bajo (un workflow con dos jobs: Python tests y dashboard).
- **Riesgo:** bajo (solo corre en GitHub; no añade secretos).

### C10. La documentación no cubre la futura capa web ni los nuevos atajos (confirmada)
- **Evidencia:** `README.md`, `AGENTS.md` y `docs/AGENT_GUIDE.md` describen CLI, pipeline, dashboard y estado en archivos, pero no hay sección de «Nuevo análisis» ni de búsqueda ni de enlaces `?t=`. `SHORTCUTS` no incluye `g n`.
- **Prueba:** `grep -n "nuevo" README.md AGENTS.md docs/AGENT_GUIDE.md` no muestra una página `/nuevo`.
- **Efecto:** agentes y usuarios no sabrán usar la nueva vía web; el contrato de agente quedaría desactualizado.
- **Coste:** bajo-medio (documentar con ejemplos reales).
- **Riesgo:** bajo.

### C11. El estado de un trabajo largo no sobrevive a un reinicio del servidor (confirmada)
- **Evidencia:** el único estado persistente es `dashboard/data/state.json` (preferencias, notas, checklist). No hay carpeta de trabajos. Si el servidor se reinicia a mitad de una descarga, no queda rastro.
- **Prueba:** `ls dashboard/data` solo muestra `state.json`.
- **Efecto:** un análisis interrumpido obliga a empezar de cero y no se puede diagnosticar qué pasó.
- **Coste:** medio (un JSON por trabajo en `dashboard/data/jobs/`, escritura atómica).
- **Riesgo:** bajo (archivos pequeños; hay que sanear el id del trabajo).

### C12. Dos fuentes de verdad para el estado de revisión pueden divergir en silencio (hipótesis parcial)
- **Evidencia:** `context.py` recalcula la revisión al vuelo (`review_folder`) y `meta.analysis.status` guarda `complete/pending`; una persona puede editar `analysis.md` y dejar `context.md` viejo hasta el siguiente `pack`.
- **Prueba:** tras editar `analysis.md`, `extracts/<id>/context.md` mantiene el texto anterior hasta ejecutar `context.py <id> --mode pack`; el estado `ready` se recalcula, pero el archivo `context.md` no se regenera solo.
- **Efecto:** un agente podría leer un `context.md` obsoleto si no vuelve a empaquetar; el paquete lo avisa solo si se regenera.
- **Coste:** bajo (el vigilante del trabajo regenera `context.md` al detectar el cambio; documentar que `context.py` es la única puerta de empaquetado).
- **Riesgo:** bajo.

### C13. El coste de Whisper no es visible para quien usa la web (confirmada)
- **Evidencia:** `extract.py` usa `MODEL_NAME` (`base` por defecto) y avisa de fallos por consola; la web no explica que la transcripción es el paso más pesado ni que `SHORTEXTRACT_MODEL=tiny` lo reduce.
- **Prueba:** ninguna pantalla menciona Whisper ni el modelo.
- **Efecto:** un usuario con poca RAM puede pensar que la web se colgó durante la transcripción.
- **Coste:** bajo (mostrar los pasos y el aviso de modelo en la página de nuevo análisis).
- **Riesgo:** bajo.

### C14. Enlaces a los artefactos del expediente incompletos en la ficha (confirmada)
- **Evidencia:** la pestaña `Datos` lista campos y archivos del expediente (`v.files`), pero la ficha solo enlaza `analysis.md` y `report.md`; `context.md` y `notes.md` no se enlazan aunque existen desde las últimas iteraciones.
- **Prueba:** `VideoDetail.tsx` enlaza solo `v.analysis` y `v.report`.
- **Efecto:** el usuario web no puede abrir el paquete de contexto ni sus notas físicas desde la ficha.
- **Coste:** bajo (dos enlaces más).
- **Riesgo:** bajo.

### C15. Riesgo de que el nuevo endpoint de trabajos se abuse o ejecute entradas raras (hipótesis preventiva)
- **Evidencia:** `serve.py` solo escucha en `127.0.0.1`, pero un endpoint que recibe URLs y lanza subprocesos debe validar esquema (`http/https`), longitud, número de trabajos concurrentes y comando; nunca debe pasar la URL a una shell.
- **Prueba:** se probará con URLs inválidas (`file:///etc/passwd`, `javascript:`, texto vacío, 5 000 caracteres) y con dos solicitudes simultáneas: la primera debe encolar la segunda.
- **Efecto:** sin validación habría riesgo de inyección o de agotar el equipo.
- **Coste:** bajo (validación y cola de un carril).
- **Riesgo:** bajo una vez validado.

## 3. Orden y puntuación

Puntuación de 1 a 5 en dependencia (necesario antes), impacto, certeza, verificabilidad; el riesgo resta (1–5). Empate: dependencia.

| # | Bloque | Dependencia | Impacto | Certeza | Riesgo (resta) | Verificabilidad | Total |
|---|---|---|---|---|---|---|---|
| B1 | API de trabajos `/api/analyze` + SSE + persistencia en `jobs/` | 5 | 5 | 4 | 2 | 5 | 17 |
| B2 | Página «Nuevo análisis» con pasos en vivo y traspaso al agente | 4 | 5 | 4 | 2 | 5 | 16 |
| B3 | Navegación y atajo `g n` + enlace en guía | 3 | 2 | 5 | 1 | 5 | 14 |
| B4 | Enlaces `?t=` y sincronización de la URL al saltar | 1 | 3 | 5 | 1 | 5 | 13 |
| B5 | Filtro de líneas en la pestaña Transcripción | 1 | 3 | 5 | 1 | 5 | 13 |
| B6 | Cabeceras de seguridad, `/api/health` y validación de entrada | 3 | 3 | 5 | 1 | 5 | 15 |
| B7 | Pruebas unitarias Python (`tests/`, `unittest`) | 2 | 4 | 5 | 1 | 5 | 15 |
| B8 | CI de GitHub Actions (Python + dashboard) | 4 | 4 | 5 | 1 | 5 | 17 |
| B9 | Búsqueda global `/api/search` + página `/buscar` | 3 | 4 | 4 | 2 | 4 | 13 |
| B10 | Enlaces a `context.md` y `notes.md` en la ficha | 1 | 2 | 5 | 1 | 5 | 11 |
| B11 | Documentación (README, AGENTS, guía, skills, llms.txt) | 4 | 3 | 5 | 1 | 5 | 16 |
| B12 | Cierre de la fusta 2 con evidencia y revisiones | 5 | 3 | 5 | 1 | 5 | 17 |

Orden de ejecución: **B4 → B5 → B10 → B1 → B6 → B2 → B3 → B7 → B9 → B8 → B11 → B12**. Los bloques pequeños y sin dependencias van primero para dejar verde temprano; B1 es el corazón y va antes que la página; B7/B8 consolidan; B9 añade búsqueda; B11 documenta lo real; B12 cierra con medidas.

## 4. Detalle por bloque

Cada bloque indica archivos, contrato, cambio, casos límite, qué no se toca, comando de prueba, coste, reversión y «hecho cuando». La fusta 2 (implementación) reproduce estos contratos uno a uno y anota la evidencia real.

### B4. Enlaces a un segundo concreto (`?t=`) y URL sincronizada

- **Archivos:** `dashboard/src/pages/VideoDetail.tsx` (lectura del parámetro y actualización al saltar); `dashboard/src/lib/router.ts` solo si hace falta exponer la query (no se toca si `window.location.search` basta).
- **Contrato:** `/videos/<id>?t=<segundos>` abre la ficha con el reproductor situado en ese segundo (sin forzar reproducción). Cada salto manual (transcripción, subtítulos, fotograma) actualiza la URL con `history.replaceState` a `?t=<segundos redondeados>` sin recargar ni apilar historial. Un `t` no numérico, negativo o mayor que la duración se ignora o se limita a la duración.
- **Cambio:** en `Detail`, leer `new URLSearchParams(window.location.search).get('t')` una vez al montar; cuando el `<video>` tenga metadatos (`loadedmetadata` o `readyState >= 1`), fijar `currentTime` en `min(max(0, t), duration - 0.05)` y `setActiveT(t)`. En `seek(t)` añadir `history.replaceState(null, '', \`/videos/${v.id}?t=${t.toFixed(1)}\`)` (o quitar la query si `t` es 0). En la pestaña Transcripción, añadir además un botón/enlace por línea para copiar el enlace al momento es opcional; no se requiere para cerrar el bloque (se anota como mejora futura).
- **Casos límite:** video sin archivo local (`v.video` vacío) → no se intenta seek; `t` con decimales; video de 7 s con `t=999` → se limita; cambio de video sin desmontar (no ocurre: `Detail` usa `key={v.id}`); recarga con `?t=` manteniendo el idioma traducido.
- **Qué no se toca:** el helper `seek()` ya probado para reproducir tras clic; el autoplay del clic se mantiene; la carga inicial con `?t=` no debe robar el foco ni hacer scroll.
- **Prueba:** `.venv/Scripts/python.exe dashboard/serve.py` + navegador: abrir `/videos/Y8IJi7iP5vk?t=12` y comprobar `video.currentTime ≈ 12` y `paused === true`; pulsar línea `0:07` y comprobar que `location.search` pasa a `?t=7.0` y que suena desde ~7 s; abrir `?t=abc` y comprobar que empieza en 0 sin errores en consola.
- **Coste:** ~20 líneas.
- **Reversión:** quitar el `useEffect` de lectura y la línea de `replaceState`; no hay cambios de datos.
- **Hecho cuando:** las tres comprobaciones anteriores pasan y `bun run typecheck` sigue en verde.

### B5. Filtro de líneas en la pestaña Transcripción

- **Archivos:** `dashboard/src/pages/VideoDetail.tsx` (componente `Transcripcion`).
- **Contrato:** un campo de texto sobre la lista filtra en vivo, sin distinguir mayúsculas ni tildes, por el texto mostrado (traducido si hay idioma activo) y por el texto original si existe; muestra «N de M líneas» y un estado vacío claro. El filtro no altera el orden, no cambia el índice de las líneas originales emparejadas por posición (revisar que `originals[i]` siga usando el índice original: se filtra sobre pares `{seg, orig, index}`), y `activeT` sigue resaltando la línea activa. Al cambiar de idioma o de video, el filtro se limpia.
- **Casos límite:** texto con expresiones regulares o caracteres especiales (usar `includes` sobre texto normalizado, no `RegExp`); espacios sobrantes; transcripción vacía; teclado (el campo no debe disparar atajos globales como `/` o `g`).
- **Qué no se toca:** el botón de cada línea y su `aria-label` de salto; el tamaño de letra (`prefs.transcriptScale`); la columna de tiempo.
- **Prueba:** abrir la ficha de MrBeast, escribir «shoe» en el filtro → quedan solo las líneas que contienen «shoe»; borrar → vuelve el total «22»; escribir «zzzz» → estado vacío; con idioma francés, buscar «vas-y» encuentra la línea traducida.
- **Coste:** ~30 líneas.
- **Reversión:** eliminar el estado del filtro y el `useMemo`; la lista vuelve a renderizar íntegra.
- **Hecho cuando:** las cuatro pruebas de teclado/ratón pasan y el contador coincide con las líneas visibles.

### B10. Enlaces a `context.md` y `notes.md` en la ficha

- **Archivos:** `dashboard/build.py` (añadir en `load_video` dos campos booleanos/ruta si existe), `dashboard/src/data.ts` (tipos `context` y `notes`), `dashboard/src/pages/VideoDetail.tsx` (pestaña `Datos` y bloque de Archivos).
- **Contrato:** `data.json` expone `"context": "/extracts/<id>/context.md"` y `"notes": "/extracts/<id>/notes.md"` cuando los archivos existen, o cadena vacía si no. La ficha muestra enlaces solo cuando la cadena no está vacía (nunca un enlace roto). En `Datos` se añade la fila «Expediente» con esos enlaces; en la lista de archivos se mantienen los actuales.
- **Casos límite:** video sin `context.md` (recién extraído) → no se muestra enlace y el JSON lo deja vacío; `notes.md` desaparece cuando se limpian notas → la ficha deja de enlazarlo al regenerar `data.json` (no es obligatorio regenerar al instante; se documenta que `dashboard/build.py` refresca los campos). No se sirve `notes.md` fuera de `/extracts` (ya está cubierto por el montaje seguro).
- **Qué no se toca:** la generación de `index.html`, el contrato de `meta.json`, la lógica de revisión.
- **Prueba:** `.venv/Scripts/python.exe dashboard/build.py` y comprobar con `python -c` que los 6 videos tienen `context` no vacío; `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/extracts/Y8IJi7iP5vk/context.md` → 200; en la ficha, la pestaña Datos muestra el enlace y abre el Markdown.
- **Coste:** ~25 líneas repartidas en 3 archivos.
- **Reversión:** quitar los dos campos de `load_video`, los tipos y los dos enlaces.
- **Hecho cuando:** el JSON valida, el enlace abre 200 y el typecheck pasa.

### B1. API local de trabajos: `/api/analyze`, `/api/jobs`, eventos SSE y persistencia

Este es el bloque central. Se implementa en un módulo nuevo `dashboard/jobs.py` (lógica y persistencia, sin HTTP) más los endpoints en `dashboard/serve.py`, de modo que la lógica pueda probarse con `unittest` sin levantar el navegador.

- **Archivos:** `dashboard/jobs.py` (nuevo), `dashboard/serve.py` (inyección del gestor y rutas), `.gitignore` (`dashboard/data/jobs/`), `dashboard/data/jobs/.gitkeep` no necesario (la carpeta se crea al vuelo).
- **Contrato HTTP:**
  - `POST /api/analyze` cuerpo JSON `{"url": "<http(s)://…>", "langs": ["en","fr"]}`. Respuesta `202 {"ok": true, "job": <snapshot>}`. Errores: `400` si el JSON falta, la URL no es `http/https`, está vacía o supera 2048 caracteres, o algún idioma no cumple `^[a-z]{2,3}$` o hay más de 6; `429` si ya hay 3 trabajos activos (queued/running/awaiting_analysis); `503` si el gestor no está disponible. El cuerpo máximo reutiliza `MAX_BODY`.
  - `GET /api/jobs` → `{"ok": true, "jobs": [<snapshot resumido>, …]}` últimos 20 ordenados por `created_at` descendente.
  - `GET /api/jobs/<job_id>` → `{"ok": true, "job": <snapshot>}` o `404`.
  - `GET /api/jobs/<job_id>/events` → `Content-Type: text/event-stream`, sin caché. Envía `event: update` con `data: <snapshot JSON>` inmediatamente y en cada cambio; `: ping` cada 15 s; termina tras enviar el estado terminal (`done` o `error`). Si el cliente se desconecta, el hilo de suscripción sale sin afectar al trabajo.
- **Snapshot del trabajo:** `{id, url, langs, status, created_at, updated_at, video_id, steps: [{key, label, status, detail, started_at, ended_at}], log: "<últimas ~40 líneas>", prompt: "<texto para copiar en Freebuff cuando awaiting_analysis>", context: "<método/url del context.md>", review: {ok, errors, warnings} | null, error: null|string}`. Estados: `queued → running → awaiting_analysis → done` o `error` en cualquier punto. Pasos: `probe` (resolver id con yt-dlp), `download`, `captions`, `transcribe_frames` (Whisper + fotogramas + report + meta + plantilla), `translate` (si `langs` no está vacío), `sources` (paquete de fuentes para el agente), `wait_analysis` (en espera de `analysis.md`; detalle: «pégalo en Freebuff o escribe analysis.md»), `finalize` (rebuild + build.py + context.py pack), `review` (resultado final).
- **Comportamiento del trabajador:** un hilo por trabajo; los trabajos se encolan en un `ThreadPoolExecutor(max_workers=1)` para no saturar CPU con dos Whisper a la vez. Cada paso se marca `running` al empezar y `done`/`error` al terminar, con `detail` legible y se persiste el JSON en `dashboard/data/jobs/<id>.json` con escritura atómica (`.tmp` + `replace`). El log captura la salida estándar de las funciones invocadas con `contextlib.redirect_stdout(io.StringIO())` dentro del hilo trabajador y guarda las últimas 40 líneas.
- **Fase `awaiting_analysis`:** tras `sources`, el trabajador guarda `prompt` (el paquete `context.sources_to_markdown` con instrucciones) y sondea `extracts/<video_id>/analysis.md` cada 2 s hasta que el contenido cambie respecto a la plantilla inicial (sin «(pendiente» y con `Estado: completo` o, como mínimo, ausencia de `_(pendiente` y al menos un título H1 distinto). Límite: 6 horas; al superarlo el trabajo pasa a `error` con detalle «tiempo de espera agotado». Mientras espera, el estado sigue siendo `awaiting_analysis` y los suscriptores SSE reciben el snapshot inicial; no se emiten pings de estado pero sí `: ping`.
- **Finalización:** cuando detecta el análisis escrito, ejecuta `extract.rebuild(outdir)`, vuelve a traducir si hay idiomas pendientes (`translate_video` con `force=False`), ejecuta `dashboard/build.py` (una vez por trabajo, no por paso), calcula `review_folder` y `build_pack`, guarda `extracts/<id>/context.md` y termina con `status = "done"` si `review.ok`, o `"error"` con `review` adjunto si hay errores. Si `extract.process` falla (URL privada, caída de red), el paso en curso queda `error` y el trabajo `error` con el mensaje recortado a 500 caracteres.
- **Seguridad:** el id del trabajo es `uuid4().hex[:12]`; el nombre del archivo se valida contra `^[a-f0-9]{12}$`; nunca se invoca una shell (todo son llamadas a funciones Python); la URL se pasa como argumento a yt-dlp, no se concatena en comandos; el cuerpo JSON se limita a `MAX_BODY`; no se aceptan cookies desde la web; el servidor sigue en `127.0.0.1`.
- **Persistencia y reinicios:** al arrancar el gestor se leen los JSON de `dashboard/data/jobs/`; cualquier trabajo en `queued`, `running` o `awaiting_analysis` se marca `error` con detalle «interrumpido por reinicio del servidor» (evita trabajos fantasma). Los trabajos `done` y `error` se conservan para el historial.
- **Casos límite:** dos POST simultáneos → segundo trabajo encolado; URL de una lista de reproducción → `extract.process` usa `noplaylist`; video que ya existe en `extracts/` → se reutiliza la carpeta y se sobrescribe la plantilla solo si `analysis.md` no existe (extract.py ya lo respeta); idioma pedido igual al original → `translate.py` lo omite; cliente SSE que cierra la pestaña → el trabajo sigue; nombre de video con caracteres raros → la carpeta la nombra yt-dlp con el id; `analysis.md` escrito con errores de revisión → el trabajo termina en `error` pero con `video_id` y enlaces para corregir.
- **Qué no se toca:** `context.py` (se reutilizan sus funciones), `extract.py`, `translate.py`, el endpoint `/api/state`, el montaje `/extracts`, el servidor de archivos estáticos. No se usa ni lanza el CLI de Freebuff: el traspaso es copiar el prompt.
- **Prueba:** (1) `POST /api/analyze` con `{"url":"ftp://x"}` → 400; con `{}` → 400; con URL válida en un video corto ya existente (`Y8IJi7iP5vk`) → 202 y el trabajo avanza hasta `awaiting_analysis`; (2) escribir el `analysis.md` (en la prueba real de la fusta 2 se lanzará sobre un video nuevo de pocos segundos o se reutilizará uno existente; para no descargar de nuevo se admite que el trabajo siga el flujo completo con un video existente y su análisis ya completo → `done`); (3) `curl -N /api/jobs/<id>/events` muestra eventos y cierra; (4) dos POST seguidos → el segundo queda `queued`; (5) reiniciar el servidor con un trabajo en marcha → queda `error` «interrumpido».
- **Coste:** ~300 líneas Python nuevas (jobs.py ~230, rutas ~70) y ~25 de plomería.
- **Reversión:** borrar `dashboard/jobs.py`, quitar las rutas `/api/analyze` y `/api/jobs*` de `serve.py` y la carpeta `dashboard/data/jobs/`; la web vuelve al estado actual.
- **Hecho cuando:** los cinco grupos de prueba pasan, el JSON del trabajo sobrevive a reinicio del servidor, los tests de `jobs.py` (saneado, persistencia, transiciones con funciones simuladas) están en verde y una petición SSE recibe al menos un `update` y el cierre.

### B6. Cabeceras de seguridad, `/api/health` y validación de entrada

- **Archivos:** `dashboard/serve.py`.
- **Contrato:** todas las respuestas normales llevan `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` y `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'`. Las respuestas 206 de vídeo y las JSON también las llevan (usar `end_headers`). `GET /api/health` devuelve `200 {"ok": true, "jobs_active": <n>, "extracts": <n>, "state_file": true|false}`. El cuerpo de cualquier POST se rechaza si supera `MAX_BODY` (ya existe en `/api/state`; se reutiliza para `/api/analyze`). Los métodos no permitidos en `/api/*` responden `405` con JSON `{"ok": false, "error": …}` en vez de HTML.
- **Casos límite:** no romper la carga de fuentes de Google ni los estilos en línea de React; `EventSource` usa `/api/jobs/<id>/events` (mismo origen, permitido por `connect-src 'self'`); imágenes de `/extracts/` son del mismo origen; `blob:` permitido para futuras descargas; cabeceras duplicadas si se llama dos veces a `end_headers` (Python no lo hace en flujo normal).
- **Qué no se toca:** CORS (no se añade; mismo origen), `--port`, ruta de `dist`.
- **Prueba:** `curl -sI http://127.0.0.1:8000/ | grep -i "content-security\|x-content-type\|referrer"` muestra las tres; `GET /api/health` → 200 JSON; `PUT /api/state` → 405 JSON; la app carga fuentes y estilos sin errores CSP en consola (revisar logs del navegador).
- **Coste:** ~35 líneas.
- **Reversión:** quitar las cabeceras de `end_headers` y la ruta `/api/health`.
- **Hecho cuando:** las tres cabeceras aparecen en HTML, JSON y 206; health responde; consola sin violaciones CSP.

### B2. Página «Nuevo análisis» con pasos en vivo y traspaso al agente

- **Archivos:** `dashboard/src/pages/NewAnalysis.tsx` (nuevo), `dashboard/src/App.tsx` (ruta `/nuevo`), `dashboard/src/data.ts` (tipos `Job`, `JobStep`, estados, y opciones de idioma), `dashboard/src/pages/Guide.tsx` o `data.ts` (`SHORTCUTS`, `CHECKLIST_STEPS` no), estilos con Tailwind existentes (sin CSS nuevo salvo clases utilitarias).
- **Contrato de UI:**
  - Cabecera con `PageHeader` («Nuevo análisis», eyebrow «Web local», lede que explica: la extracción corre en tu PC; el estudio lo escribe un agente a partir del prompt; nada se envía a servicios de pago).
  - Formulario: campo URL (`TextInput`, `type="url"`, requerido, placeholder), casilla/selector de idiomas de traducción con las opciones comunes (`en, fr, pt, de, it, es`) como botones tipo chip seleccionables (múltiple, vacío = sin traducción), aviso «Whisper es el paso más pesado; puedes bajar el modelo con SHORTEXTRACT_MODEL=tiny», botón «Analizar» (se desactiva mientras envía). Validación cliente: URL `http(s)` con mensaje de error accesible; errores del servidor (400/429/503) mostrados en un panel con rol `alert`.
  - Al aceptar (202): se guarda el id, se abre `EventSource('/api/jobs/<id>/events')` y se pinta una línea de tiempo vertical con los pasos (`probe`, `download`, `captions`, `transcribe_frames`, `translate`, `sources`, `wait_analysis`, `finalize`, `review`): icono por estado (reloj pendiente, spinner en curso, check hecho, alerta error), etiqueta, detalle y duración cuando termina. Debajo, un bloque `<details>` con el log (últimas líneas, monoespaciado, `scroll-thin`). Si el EventSource falla, se activa un `setInterval` de 2 s con `GET /api/jobs/<id>` como respaldo y se muestra un aviso discreto.
  - Estado `awaiting_analysis`: panel destacado con el botón «Copiar instrucciones para el agente» (usa `navigator.clipboard.writeText(job.prompt)` y toast de confirmación) y texto que explica los dos caminos: pegar el prompt en Freebuff (o cualquier agente) o escribir a mano `extracts/<id>/analysis.md`; se muestra también el enlace a la carpeta y a `analysis.md`. No se intenta abrir ni controlar Freebuff.
  - Estado `done`: panel de éxito con enlace «Ver ficha del video» (`/videos/<video_id>`), enlace a `context.md` y resumen de la revisión (avisos si los hay). Estado `error`: panel con el mensaje, el paso donde falló y botón «Reintentar» que vuelve a enviar la misma URL.
  - Historial: panel «Trabajos recientes» con `GET /api/jobs` (id corto, URL, estado, fecha relativa, enlace a la ficha si `video_id` existe); se carga al montar y al terminar un trabajo. Si el endpoint no responde (por ejemplo `bun run dev` sin API), la página muestra un aviso claro «La API local solo está disponible con dashboard/serve.py» y desactiva el botón.
  - Accesibilidad: `aria-live="polite"` en la línea de tiempo; botones con nombre; foco al panel de resultado; no depender solo del color (texto de estado).
- **Casos límite:** job sin pasos aún (`queued`); `langs` vacío; respuesta 429 con mensaje; SSE que se reconecta (EventSource automático) y no duplica pasos (se reemplaza el snapshot completo); desmontar la página cierra el EventSource (`useEffect` cleanup); trabajo terminado mientras la pestaña estaba cerrada (`GET /api/jobs/<id>` lo muestra al volver desde el historial).
- **Qué no se toca:** el store global (la página usa fetch propio); las páginas existentes; no se añade dependencia npm.
- **Prueba:** en el navegador, con `serve.py`: (1) URL inválida → error de validación sin llamada; (2) URL válida existente → se ve la línea de tiempo cambiar de paso hasta `awaiting_analysis` (o `done` si el análisis ya estaba); (3) botón copiar escribe el prompt en el portapapeles (comprobar con `navigator.clipboard.readText()` en evaluación); (4) `bun run typecheck` y build; (5) con `dashboard/serve.py` parado y `vite` sirviendo, aviso de API no disponible.
- **Coste:** ~330 líneas TSX y ~30 de tipos/rutas.
- **Reversión:** borrar `NewAnalysis.tsx`, quitar la ruta y la entrada de navegación; el resto del dashboard sigue igual.
- **Hecho cuando:** las cinco pruebas pasan, la consola no muestra errores y la página funciona con teclado.

### B3. Navegación, atajo y guía

- **Archivos:** `dashboard/src/data.ts` (`NAV`, `SHORTCUTS`), `dashboard/src/App.tsx` (ruta y teclado `g n`), `dashboard/src/app/Guide.tsx` (si lista atajos), `dashboard/src/app/TopNav.tsx`/`MobileNav.tsx` (usan `NAV`; verificar que no haya estilos que se rompan con 6 entradas en pantallas pequeñas).
- **Contrato:** `NAV` pasa a: Resumen (`/`), Videos (`/videos`), Nuevo (`/nuevo`), Buscar (`/buscar`), Comparar (`/compare`), Ajustes (`/settings`). Atajos: `g n` Nuevo, `g b` Buscar; `/` sigue llevando al buscador de Videos o, si se decide, a `/buscar` (se elige `/buscar` para coherencia y se actualiza el texto de `SHORTCUTS`). La tecla `g` seguida de letra no debe dispararse mientras se escribe en un `input`, `textarea` o `select` (verificar la lógica existente de `App.tsx`; si ya lo hace, no se toca).
- **Casos límite:** móvil (menú inferior ya existente con `MobileNav`): 6 entradas deben caber o hacer scroll horizontal; ruta activa en `/nuevo` y `/buscar`; atajo con mayúsculas (`G N`) se ignora o funciona igual (comportamiento actual).
- **Qué no se toca:** el router de 60 líneas salvo añadir las dos rutas; el orden de las entradas existentes se conserva.
- **Prueba:** teclado `g` `n` navega a `/nuevo`; `g` `b` a `/buscar`; clic en «Nuevo» y «Buscar» funciona; en 390 px de ancho el menú móvil muestra todas las entradas sin cortar; typecheck y build.
- **Coste:** ~25 líneas.
- **Reversión:** quitar entradas y atajos.
- **Hecho cuando:** las cinco comprobaciones pasan.

### B7. Pruebas unitarias Python con `unittest`

- **Archivos:** `tests/__init__.py` (vacío), `tests/test_context.py`, `tests/test_translate.py`, `tests/test_serve.py`, `tests/test_jobs.py`; sin dependencias nuevas (solo `unittest` y `tempfile` de la biblioteca estándar).
- **Contrato de las pruebas:**
  - `test_context.py`: `_parse_md` extrae título y secciones; `_check_analysis` acepta un análisis con las 7 secciones y `Estado: completo`, rechaza uno con `_(pendiente…)_` o con una sección vacía, y en modo traducido acepta títulos en otro idioma mientras haya 7 secciones no vacías; `review_folder` sobre una carpeta temporal mínima (meta.json, analysis.md válido, report.md, frames/f_001.jpg y contact_01.jpg, transcript.json con un segmento) devuelve `ok=True` sin errores; sin frames devuelve error `frames`; sin transcripción ni subtítulos devuelve aviso, no error; `pack_to_markdown` incluye las secciones «Revisión», «Estudio», «Transcripción con marcas de tiempo» y «Notas y revisión del usuario» cuando hay `notes.md`.
  - `test_translate.py`: `_fix_md_spacing` repara `##Resumen`, `-punto` y `1.uno` pero deja intactos `**negrita**`, `1.5 metros`, `## Resumen`; `protect`/`restore` conservan código en línea, URLs y marcas de tiempo; `translate_markdown` con un traductor falso inyectado (sustituyendo `translate_raw` por una función que devuelve `"@@0@@ y [x](y)"` o el texto en mayúsculas) mantiene la estructura de líneas y restaura los marcadores; `translate_segments` mantiene `start`/`end` y el número de segmentos cuando el traductor falso devuelve una línea por segmento.
  - `test_serve.py`: `sanitize_state` descarta claves desconocidas, rechaza ids con `../`, recorta columnas no strings y convierte `watched` a booleano; `write_state`/`export_notes` con `STATE_FILE` y `EXTRACTS` redirigidos a un directorio temporal crean `state.json` y `extracts/<id>/notes.md` con «Revisado: sí», checklist y notas, y borran `notes.md` cuando el estado queda vacío; el manejador HTTP (servidor en un puerto efímero `127.0.0.1:0` en un hilo) responde `200` con `Accept-Ranges: bytes` a `GET /` y `206` con `Content-Range` a `GET /extracts/<id>/media/video.mp4` con `Range: bytes=0-99`; `GET /api/health` devuelve JSON; `PUT /api/state` devuelve 405 JSON.
  - `test_jobs.py`: validación de URL/idiomas (`ftp://`, vacío, demasiados idiomas, idioma inválido → error de validación); creación de trabajo escribe `dashboard/data/jobs/<id>.json` en un directorio temporal y el snapshot tiene los pasos esperados en estado `pending`; transición de pasos (`running` → `done`) persiste y notifica a un suscriptor simulado; un trabajo `running` huérfano en disco se marca `error` al cargar («interrumpido por reinicio»); la función de trabajador completa un flujo simulado con funciones inyectadas (extract/translate/build falsos) y termina en `done`.
- **Casos límite:** pruebas que no dependan de red ni de FFmpeg ni de Whisper; todas usan `tempfile.TemporaryDirectory`; las rutas se construyen con `pathlib`; los tests no deben leer el estado real del usuario ni escribir en `extracts/` real; `test_serve` no debe abrir el puerto 8000 (usar `0`).
- **Qué no se toca:** no se modifica el código de producción solo para hacer tests fáciles salvo extraer funciones puras ya previstas; no se añade pytest ni dependencias.
- **Prueba:** `.venv/Scripts/python.exe -m unittest discover -s tests -v` → todas en verde; ejecutar dos veces seguidas para comprobar que no dejan residuos (carpetas temporales limpias).
- **Coste:** ~250–300 líneas de test.
- **Reversión:** borrar `tests/`; no afecta a producción.
- **Hecho cuando:** el descubrimiento encuentra al menos 15 pruebas, todas pasan y no queda basura en `dashboard/data/` ni en `extracts/`.

### B8. Integración continua con GitHub Actions

- **Archivos:** `.github/workflows/ci.yml`.
- **Contrato:** disparadores `push` a `main` y `pull_request`; permisos mínimos (`contents: read`); dos jobs:
  - `python`: `ubuntu-latest`, pasos checkout, `actions/setup-python@v5` con Python 3.12, instalar solo lo necesario para tests (no hace falta faster-whisper ni ffmpeg porque los tests no los usan; instalar `pillow` si `extract.py` lo importa al importar `context`: sí, `context.py` importa `extract` dentro de funciones, pero `test_context` importa `context` que a su vez importa `translate` y no `extract` a nivel de módulo; `serve.py` no necesita nada; aun así se instala `pillow` por seguridad y rapidez), ejecutar `python -m unittest discover -s tests -v`.
  - `dashboard`: `ubuntu-latest`, checkout, `oven-sh/setup-bun@v2` (bun latest), `cd dashboard && bun install --frozen-lockfile && bun run typecheck && bun run build`.
- **Casos límite:** `bun.lock` existe y está versionado; el build de Vite no necesita Python; la matriz no usa secretos; los tests de `serve` abren sockets locales (permitido en runners); no se usa caché frágil (opcional caché de bun).
- **Qué no se toca:** no se añade despliegue ni publicación; no se ejecuta nada que use el estado real del repo (`state.json` versionado no se modifica en CI).
- **Prueba:** validar el YAML con Python (`yaml` no está; usar revisión manual y `gh workflow list` tras push si se desea; no se puede ejecutar Actions en local, así que la evidencia será la ejecución de los mismos comandos en local y, tras el push, `gh run list`/`gh run view`). Se acepta como verificación local ejecutar exactamente los comandos del workflow.
- **Coste:** ~35 líneas YAML.
- **Reversión:** borrar el workflow.
- **Hecho cuando:** los mismos comandos del workflow pasan en local y el archivo es YAML válido (comprobado con `python -c` y un parser simple o revisión de indentación).

### B9. Búsqueda global (`/api/search` + página `/buscar`)

- **Archivos:** `dashboard/serve.py` (endpoint de solo lectura), `dashboard/src/pages/Search.tsx` (nuevo), `dashboard/src/App.tsx` (ruta), `dashboard/src/data.ts` (tipos `SearchHit`), `dashboard/src/lib/format.ts` si hace falta normalizar.
- **Contrato HTTP:** `GET /api/search?q=<texto>` → `200 {"ok": true, "q": "...", "total": <n videos>, "results": [{id, title, platform, uploader, thumbnail, fields: [{name: "título|resumen|estudio|transcripción|subtítulos", match: "fragmento con hasta 120 caracteres alrededor"}], score}]}`. Búsqueda sin distinguir mayúsculas ni tildes (`unicodedata.normalize`), por palabras (todas deben aparecer en el video, en cualquier campo); puntuación simple: título 5, resumen 3, estudio 2, transcripción 1; orden descendente por puntuación y luego por fecha. `q` vacío o de menos de 2 caracteres → `400 {"ok": false, "error": "escribe al menos 2 caracteres"}` o `200` con resultados vacíos (se elige 400 con mensaje claro). El endpoint lee `dashboard/public/data.json` y cachea el índice en memoria hasta que cambie el `mtime` del archivo; no escribe nada en disco.
- **Contrato de UI:** `/buscar?q=...` con campo de búsqueda grande, debounce de 250 ms, resultados agrupados por video: miniatura, título enlazado a la ficha, plataforma/autor, y por cada campo coincidente una etiqueta y el fragmento con la coincidencia resaltada (construir nodos `<mark>` troceando por el texto buscado, sin `dangerouslySetInnerHTML`). Estado inicial con sugerencias («prueba: HyperFrames, MrBeast, Whisper»); estado vacío («Sin resultados para …»); error de API (solo ocurre con `vite` sin `serve.py`) con aviso claro; enlace «Ver en Videos» que lleva el término al filtro `?q=`.
- **Casos límite:** consultas con acentos (`transcripcion` encuentra «Transcripción»), con regex (`a+b (c)`) tratadas como texto literal, con varias palabras en campos distintos del mismo video (cuenta como coincidencia del video), `q` muy largo (recortar a 120 caracteres); videos sin transcripción (solo busca en lo que exista); `data.json` ausente → `503` con mensaje.
- **Qué no se toca:** el buscador de la tabla de Videos (se mantiene), `data.json` (no se cambia su esquema), el estado en archivos.
- **Prueba:** `curl "http://127.0.0.1:8000/api/search?q=motion"` devuelve al menos 2 videos (los de repos de GitHub) con campos «título»/«transcripción»; `curl "...?q=transcripcion"` encuentra videos por «Transcripción limpia…» o texto; en `/buscar?q=shoe`, escribir «shoe» filtra y el `<mark>` aparece en el fragmento; consulta vacía muestra ayuda; `bun run typecheck` y build.
- **Coste:** ~90 líneas Python + ~160 líneas TSX.
- **Reversión:** quitar la ruta `/api/search`, la página y la entrada de navegación.
- **Hecho cuando:** los casos de prueba pasan y la búsqueda no rompe el arranque si `data.json` no existe.

### B11. Documentación de todo lo nuevo

- **Archivos:** `README.md`, `AGENTS.md`, `docs/AGENT_GUIDE.md`, `dashboard/README.md`, `.agents/skills/shortextract/SKILL.md`, `.claude/skills/shortextract/SKILL.md`, `llms.txt`.
- **Contrato:** cada documento añade, en su nivel: la página `/nuevo` (pegar URL, ver pasos, copiar prompt para Freebuff; sin automatizar el CLI), los endpoints nuevos (`/api/analyze`, `/api/jobs`, `/api/jobs/<id>/events`, `/api/health`, `/api/search`), el requisito de que el formulario solo funciona con `dashboard/serve.py` (no con `vite` a secas), los enlaces `?t=`, el filtro de transcripción, `/buscar` y su atajo, las pruebas (`python -m unittest discover -s tests`) y el workflow de CI. `AGENTS.md` y la guía aclaran que el flujo de agentes sigue siendo `context.py` y que la web es otra puerta al mismo motor; la búsqueda y los trabajos no cambian el paquete de contexto. `llms.txt` añade las nuevas rutas y comandos.
- **Casos límite:** no duplicar manuales enteros; en `AGENT_GUIDE` extender las secciones existentes (comandos, dashboard, troubleshooting) en vez de crear otro documento; mantener el idioma de cada archivo (README en inglés, guía/AGENTS/planes en español o inglés según su estilo actual); no documentar características no implementadas como si existieran; separar claramente «no incluido» (análisis automático por API de modelo, MCP, cancelar trabajos).
- **Qué no se toca:** los contratos ya documentados de `context.py`, `notes.md`/`state.json`, traducción y despliegue local; no se renombran archivos.
- **Prueba:** revisar que cada comando documentado se ejecutó tal cual; `grep` de las rutas nuevas en los documentos; enlaces relativos correctos (los `docs/AGENT_GUIDE.md#…` existen); verificar que `AGENTS.md` sigue siendo autocontenido.
- **Coste:** ~120 líneas repartidas.
- **Reversión:** revertir los cambios de documentación del commit.
- **Hecho cuando:** un lector nuevo puede usar `/nuevo` y `/buscar` solo con el README, y un agente encuentra los endpoints nuevos en AGENTS.md.

### B12. Cierre de la fusta 2: evidencia y revisiones

- **Archivos:** `docs/superpowers/plans/2027-01-01-fusta2-implementacion-50k.md` (plan y bitácora de la segunda fusta; se escribe y mide aparte con su propio objetivo de 50 KB).
- **Contrato:** la fusta 2 registra, por cada bloque del plan: contrato aplicado, archivos tocados, salida real de la prueba (código y texto), medidas (tamaños, tiempos, líneas), riesgos, reversión y estado; incluye las cuatro revisiones (causa raíz, límites, orden/tamaño/coste, evidencia) y el cierre que aprende; guarda lecciones en la memoria de fusta y mide su propio peso con `wc -c` (banda 45 000–55 000 B).
- **Casos límite:** no afirmar pruebas no ejecutadas; si alguna prueba no se puede correr (por ejemplo, ejecución remota de GitHub Actions antes del push), se escribe explícitamente como no comprobada y se indica cómo verificarla después; las medidas de bytes se toman sobre el archivo final.
- **Qué no se toca:** no se recorta contenido real para ajustar peso; si el documento supera 55 000 B por sustancia, se usa tal cual y se anota.
- **Prueba:** `wc -c` de ambos planes; ejecución de la batería final de comprobaciones (tests Python, typecheck, build, curl de endpoints, navegador).
- **Coste:** tiempo de redacción y ejecución.
- **Reversión:** no aplica (documento).
- **Hecho cuando:** ambos documentos están medidos, los tests pasan, la app arranca y cada afirmación tiene su evidencia.

## 5. Alternativas descartadas (con motivo)

1. **Lanzar Freebuff CLI automáticamente desde el servidor.** La versión instalada 0.2.39 es interactiva; sus términos prohíben bots/scripts y exigen presencia humana. Además mezclaría la identidad del usuario con procesos del servidor. Se sustituye por el traspaso con prompt copiable y detección del `analysis.md` escrito por un agente iniciado por la persona.
2. **Llamar a la API gratuita de un modelo de visión para automatizar el análisis.** Sería legítimo con clave propia, pero exige decidir proveedor, gestionar cuota, claves y coste, y el usuario aún no lo ha pedido; se deja el trabajo preparado (`awaiting_analysis` es el punto de inserción) y documentado como fase siguiente.
3. **Ejecutar el pipeline en GitHub Actions al enviar el formulario.** Un repo público no debe ejecutar trabajo arbitrario lanzado desde una web local sin secretos ni control de cuota; además los artefactos habría que devolverlos. Se descarta para esta iteración.
4. **Servidor HTTP con FastAPI/Flask en vez de `http.server`.** Añade dependencias y un segundo servidor que empaquetar; el estándar actual permite SSE con hilos y ya funciona. Se mantiene `ThreadingHTTPServer`.
5. **WebSockets para el progreso.** SSE es unidireccional, cabe en `http.server` sin librerías y se reconecta solo. Se descarta WS.
6. **Guardar trabajos en SQLite.** Un JSON por trabajo es suficiente para decenas de ejecuciones, se lee y depura a mano y no añade dependencias.
7. **Buscar en el cliente cargando todo `data.json`.** `data.json` ya viaja al cliente para el dashboard (113 KB), pero la búsqueda en servidor permite crecer a cientos de videos sin descargar todo; además el endpoint sirve para agentes. Se elige servidor con índice cacheado en memoria.
8. **Convertir la ficha en modal con scroll interno.** Ya se corrigió ese bug; la página completa con scroll del documento es superior y no se toca.
9. **Un editor web de `analysis.md`.** Dos fuentes de verdad y riesgo de pisar al agente; se mantiene el archivo como verdad y la ficha solo enlaza.
10. **Eliminar `localStorage`.** Sigue siendo respaldo útil si la API no está; se conserva.

## 6. Evidencia y medidas

- Peso del plan: se mide con `wc -c` sobre el archivo final. Objetivo 50 000 B; mínimo 45 000 B (90 %). Resultado anotado en el cierre de este mismo documento tras medir.
- Comprobaciones de partida (ya ejecutadas antes del plan): `git log --oneline -1` = `bb7961e`; `dashboard/serve.py` solo tenía `/api/state`; `dashboard/data/` solo contenía `state.json`; no existía `tests/`; no existía `.github/`; `curl -s -D - -o /dev/null -H "Range: bytes=1000-1999" .../video.mp4` devolvía 206 tras el arreglo anterior; `context.py --list` mostraba 6 videos «lista».
- Medidas a tomar en la fusta 2: `python -m unittest discover -s tests -v` (número de tests y resultado), `bun run typecheck` y `bun run build` (código de salida y tamaño de `dist/assets/*.js`), `curl` a `/api/health`, `/api/analyze` (códigos 400 y 202), `/api/search`, `curl -I` de cabeceras, `wc -c` de `dashboard/jobs.py`, `NewAnalysis.tsx`, `Search.tsx`, y del plan de la fusta 2.
- Navegador (a evaluar en la fusta 2): `/nuevo` con URL inválida y válida, estado de pasos, botón copiar, `/buscar?q=`, `/videos/<id>?t=12`, filtro de transcripción, enlaces de expediente.

## 7. Revisiones del plan

- **Pasada 1 (causa raíz):** cada bloque ataca una causa listada (C1→B1/B2, C2→B1, C3→B2, C4→B6, C5→B9, C6→B4, C7→B5, C8→B7, C9→B8, C10→B11, C11→B1, C12→B1/B12, C13→B2, C14→B10, C15→B1/B6). No hay bloques de maquillaje; B3 y B11 son soporte necesario de B2/B9 y de mantenimiento.
- **Pasada 2 (límites):** se respetan las prohibiciones: nada toca media/raw; no se lanza Freebuff automáticamente; el servidor sigue en `127.0.0.1`; no se añaden dependencias Python ni npm; los tests no escriben en `extracts/` real; el estado existente no se rompe. Riesgo principal: CSP podría bloquear estilos/fuentes; se prueban cabeceras y consola.
- **Pasada 3 (orden, tamaño y coste):** el plan tiene 15 causas, 12 bloques y ~50 KB sin relleno: cada bloque trae contrato, casos límite, prueba, coste y reversión. La complejidad se concentra en B1/B2 (bien especificados) y el resto son bloques pequeños verificables. No se repite el mismo contenido entre secciones.
- **Pasada 4 (evidencia):** cada causa enuncia su evidencia y su prueba; las hipótesis (C12, C15) llevan la prueba que las confirma o falsa; los cálculos de tamaño se harán con `wc -c` al cerrar.

## 8. Cierre del plan

- **Funcionó:** partir del diagnóstico observado (solo `/api/state` en el servidor, sin `/nuevo`, sin tests) y ordenar por dependencia para que los bloques pequeños (B4, B5, B10) queden verdes antes de la capa de trabajos.
- **Costó más:** repartir el plan en partes para no exceder el límite de un mensaje y mantener las medidas exactas al final; se resolvió midiendo cada parte con `wc -c` y concatenando.
- **Lección genérica:** un plan de 50k es creíble cuando cada bloque lleva contrato, caso límite, prueba y reversión; medir antes de cerrar.
- **Guarda:** lección y plan en la memoria de fusta (`mem.cjs`), con `use --rule` de las reglas aplicadas (R1 medir antes, R2 verlo antes de afirmar).
- **Banda de plan:** se anota el resultado real de `wc -c` en el mensaje final y en la memoria; si supera 55 000 B por sustancia, se usa tal cual.
