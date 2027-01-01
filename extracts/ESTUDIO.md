# Estudio de 3 reels de Facebook (Claude Code + GitHub)

Extraído con `extract.py` el 2027-01-01. Cada reel tiene su carpeta en `extracts/<id>/` con video, audio, transcripción, subtítulos, capturas y `report.md`.

---

## 1. Reel 1238862365478915 — Uplika-official (37 s)

**Tema:** 20 repos gratuitos de GitHub convierten a Claude en un estudio de motion graphics; el reel recomienda 4.

**Resumen:** Reel de motion graphics (naranja/negro/crema) hecho con HyperFrames, con un presentador animado y un contador de pasos 1-2-3-4. Dice que solo necesitas 4 de 20 repos, muestra cada uno y termina pidiendo mirar el comentario fijado, donde están los 20 enlaces.

**Transcripción limpia (corregida con el texto en pantalla y la descripción):**
> 20 free GitHub repos turn Claude into a motion studio. You only need four.
> 1. HyperFrames — over 100,000 stars. Claude writes a web page, and this turns it into a video. This whole reel was rendered with it, then posted through Uplika.
> 2. GSAP skills — the official set. They teach Claude timing and easing, so things glide in instead of snapping.
> 3. MCP for Blender — describe a 3D scene, and Claude builds it in your open Blender file.
> 4. Video Shotcraft — 150 ready-made promo shots. Claude fills them with your screens, and you can edit each one.
> Check the pinned comment for all 20.

**Qué se ve en pantalla:**
- Intro: collage de logos con estrellas (Whisper 145K, HyperFrames 112K, GSAP 20K, three.js 123K, Lottie 33K, Anime.js 78K, Motion Canvas 23K, tsParticles 9.2K, Rough.js 23K, Matter.js 18K, MCP for Blender 40K).
- HyperFrames: contador 22,250 → 112,812 estrellas (24 dic 2025), lema "HTML in, MP4 out", código `index.html` con `tl.to(".ball", { x: 680 })`, móvil reproduciendo el reel renderizado.
- GSAP skills: tarjetas `gsap`, `gsap-core`, `skill.md`, `skill.json`; comparación "Timing" y "Glide vs Snap".
- MCP for Blender: un cubo se convierte en "a desk with a warm lamp" y luego en una escena en Blender.
- Video Shotcraft: "150 promo shots", "Your screens / Your app", 3 tarjetas de tomas.
- Cierre: comentario fijado simulado de Uplika "All 20 repos, linked" con la lista (#14 GS 114K, #15 Matter.js 18K, #16 tsParticles 9.2K, #17 Lottie 33K, #18 FFmpeg 70K).

**Datos extra de la descripción:** necesitas Claude Code en un plan de Claude de pago, Node.js y FFmpeg. Blender y Video Shotcraft son opcionales. Cada proyecto tiene su licencia (revisar antes de trabajo con clientes). Video Shotcraft usa Remotion (gratis para individuos y empresas de hasta 3 personas).

---

## 2. Reel 1179048984788311 — Ahmed Al-Ghaili (42,7 s)

**Tema:** Los mismos 4 repos explicados con más detalle técnico; el nº 4 hace el promo completo.

**Resumen:** Presentación 3D azul neón con un robot ("Otto") y una laptop-escenario. Muestra tarjetas de GitHub con licencia y estrellas, código real y una lista de tomas. Pide comentar "MOTION" para recibir 4 repos + 16 más.

**Transcripción limpia (corregida):**
> These four free GitHub repos turn Claude into a full motion studio, and number four makes the whole promo for you.
> 1. HyperFrames, with 87,000 stars. Claude writes your animation as plain HTML, and it renders straight to video. This whole reel was made with it.
> 2. GSAP skills, made by GreenSock themselves. They teach Claude real easing and timelines, so your motion stops looking robotic.
> 3. Blender MCP, Claude drives Blender for you. Ask for a 3D scene, and it builds it in front of you.
> 4. Video Shotcraft. Point it at your product, and it makes a cinematic promo in Claude Code or Codex, shot by shot with beat sync and sound.
> Comment MOTION, and I'll send you all 4 plus 16 more.

**Qué se ve en pantalla:**
- `heygen-com / hyperframes` — Apache-2.0, 87,000 ★. Código `index.html` con `data-composition-id="launch" data-width="1920" data-height="1080"`; terminal `npx hyperframes render` → `launch.mp4 1920x1080`.
- `greensock / gsap-skills` — MIT, 18,761 ★, "official GreenSock". Archivo `SKILL.md gsap-core` (name: gsap-core; description: "Official GSAP skill for the core API - easing, timeline..."). Comparación "no skill" vs "with GSAP skills" con `gsap.timeline()`.
- `ahujasid / mcp-for-blender` — MIT, 35,046 ★, "works with Blender". Prompt visible: "Build a 3D scene: a cube, a light and a camera".
- `Vincentwei1029 / video-shotcraft` — Apache-2.0, 21,654 ★. Producto: auriculares sobre pedestal con REC. Iconos de Claude Code y Codex. Lista de tomas: 01 graze-face-tour, 02 tension-camera-moves, 03 exploded-view, 04 spot-light-hero-card; línea de "beat" con forma de onda de sonido.
- Cierre: comentario "MOTION" → respuesta "Motion studio pack: 4 repos + 16 more ✓"; insignias GSAP, GSAP, Blender, Shotcraft, +16.

**Datos extra de la descripción:** los 4 son gratis y open source (Apache-2.0 / MIT). HyperFrames aparece con 87K ★ en este reel (en el otro, 112K; son datos de fechas distintas o ilustrativos).

---

## 3. Reel 1530533442320783 — Tech Explainer Guy (58,9 s)

**Tema:** 10 repos de GitHub para que Claude Code construya juegos estilo AAA; muestra 5 y menciona los otros 5.

**Resumen:** Clips de videojuego generados por IA con un narrador caricatura (traje, corbata roja, gafas). Presenta 5 repos con clips de ejemplo y dice que los otros 5 cubren texturas, animación de personajes, optimización de modelos 3D, generación procedural y crear tu propio motor. Pide comentar "GAME" para recibir los 10 enlaces.

**Transcripción limpia (corregida):**
> Claude Code can now build AAA-style games if you give it these 10 GitHub repos.
> 1. Jolt Physics. It was built by a developer at a major game studio and it's already running inside big-budget console games. Plug it in and every crash, fall and collision in your game reacts the way it would in the real world.
> 2. Terrain3D for Godot. Make huge open worlds. You can sculpt hills and valleys, paint grass, rock and snow, then scatter forests across the whole map.
> 3. Effekseer. It's a free effects editor for things like fire, smoke, sparks and spell blasts, and it drops straight into your game engine.
> 4. Voxel Tools for Godot. Your players can blow holes in the ground, carve out caves and dig tunnels, and the world keeps building itself as they explore.
> 5. Recast Navigation. This is the pathfinding tech used in some of the biggest game engines. Your enemies chase you around walls, NPCs walk to the right spot, and big crowds move without crashing into each other.
> The last five handle textures, character animation, faster 3D models, procedural worlds, and even writing your own engine from scratch.
> So if you want all 10 for yourselves, just comment GAME below and I'll send them to you.

**Qué se ve en pantalla:**
- 1. Jolt Physics: explosión al atardecer, choques de coches y camiones en la ciudad, coche aplastado.
- 2. Terrain3D: caballos ante la puerta de un castillo en ruinas, mundo abierto con montañas, pico nevado con valle verde.
- 3. Effekseer: columnas de fuego, bola de fuego con gizmo 3D, rayo azul golpeando a un mago.
- 4. Voxel Tools: cantera de vóxeles amarilla/naranja, paredes por capas, tuneladora cavando.
- 5. Recast Navigation: ciudad cenital con líneas azules de navegación, NPC en calle adoquinada, multitud de figuras naranjas/verdes cruzándose.
- Últimos 5: esqueleto corriendo (animación), clip de modelo 3D oscuro, escena de volcán/lava con iconos de mando; título 3D "GAME"; CTA comentar "GAME".

**Datos extra de la descripción:**
- Jolt Physics: física realista; usado en *Horizon Forbidden West* y *Death Stranding 2*.
- Terrain3D: entornos abiertos en Godot 4. Effekseer: efectos para Unity, Unreal y Godot. Voxel Tools: entornos destructibles en Godot. Recast Navigation: pathfinding para Unity, Unreal y Godot.
- Últimos 5: texturas y materiales, animación de personajes, optimización de modelos 3D, generación procedural de mundos, crear tu propio motor.
- Consejo: elige primero el motor de juego, dale el repo relevante a Claude Code y pídele que estudie la documentación antes de escribir código.

---

## Comparación de los 3 reels

| | 1238862365478915 | 1179048984788311 | 1530533442320783 |
|---|---|---|---|
| Autor | Uplika-official | Ahmed Al-Ghaili | Tech Explainer Guy |
| Tema | 20 repos de motion; 4 destacados | Los mismos 4 de motion, con detalle técnico | 10 repos de gamedev; 5 mostrados |
| Estilo | Motion graphics naranja/negro, presentador | 3D azul neón con robot y laptop | Clips de videojuego + narrador caricatura |
| Repos mostrados | HyperFrames, GSAP skills, MCP Blender, Video Shotcraft | HyperFrames, GSAP skills, Blender MCP, Video Shotcraft | Jolt Physics, Terrain3D, Effekseer, Voxel Tools, Recast Navigation |
| Datos concretos | 150 tomas; star counts ilustrativos | Licencias MIT/Apache-2.0; nombres de repo; 87K ★ HyperFrames; 150+ tomas | Usos en juegos reales; motores compatibles; 5 categorías extra |
| CTA | Ver comentario fijado | Comentar "MOTION" | Comentar "GAME" |
| Calidad de la info | Media: mucho bombo, pocos datos técnicos | Alta: repos, licencias, prompts, comandos | Media-alta: los 5 repos son reales y útiles; los otros 5 no se nombran |

**Puntos en común:** los tres son reels "haz esto con Claude Code + repos open source", usan un gancho visual fuerte, listas numeradas y un CTA de comentario para conseguir enlaces. Los tres son contenido promocional: los datos de estrellas y "uso en juegos AAA" deben verificarse en GitHub antes de fiarse.

**Acción práctica:** los repos útiles que se pueden probar hoy: HyperFrames (`heygen-com/hyperframes`), GSAP skills (`greensock/gsap-skills`), Blender MCP (`ahujasid/mcp-for-blender`), Video Shotcraft (`Vincentwei1029/video-shotcraft`), Jolt Physics, Terrain3D, Effekseer, Voxel Tools y Recast Navigation.

## Archivos por reel

Cada `extracts/<id>/` contiene: `video.mp4`, `audio.wav`, `meta.json`, `transcript.txt/.srt/.json`, subtítulos de Facebook (`video.*.srt`), `frames/`, `contact_01.jpg`/`contact_02.jpg` y `report.md` con el análisis visual completo.
