# shortextract · expert guide for agents

This manual makes an AI agent (or a human) an expert on the project after one read.
It covers the mental model, every command and option, the data contracts, the review
system, the context pack, translations, the dashboard, troubleshooting and recipes.
Short version for daily use: [../AGENTS.md](../AGENTS.md).

---

## 1. Mental model

shortextract turns a short video URL into a **standard folder** that another agent can
read, trust and quote:

```text
URL ─▶ extract.py ─▶ extracts/<id>/ ─▶ agent reads frames + transcript ─▶ analysis.md
                          │                                              │
                          ├─▶ translate.py ─▶ translations/<lang>/        │
                          └─▶ context.py --mode pack ◀───────────────────┘
                                  │  rebuild report + meta
                                  │  optional translate (--to)
                                  │  refresh dashboard/public/data.json
                                  │  review (errors/warnings)
                                  └─▶ context pack (stdout, JSON with --json)
                                      + extracts/<id>/context.md
```

- **`extract.py`** collects objective material (video, audio, transcript, captions,
  frames, metadata, technical report).
- **The agent** adds the subjective value: `analysis.md`, the curated study.
- **`context.py`** is the single interface an agent needs: it runs the pipeline, validates
  the result and returns a reviewed **context pack** ready to use in the conversation.
- **`dashboard/`** is the human-facing window into the same data.

Three languages meet here: the study (`analysis.md`) is written in Spanish by convention,
the source video can be in any language (Whisper detects it), and translations are stored
separately. Tell the user what is original and what is machine translation.

## 2. Setup & requirements

- Python 3.11+ virtualenv at `.venv/` with `requirements.txt`: `yt-dlp`, `faster-whisper`,
  `pillow`. `ffmpeg` and `ffprobe` must be on `PATH`. Node/Bun only for the dashboard.
- Interpreter: `.venv/Scripts/python.exe` on Windows, `.venv/bin/python` on macOS/Linux.
  Always run commands from the project root.
- Recreate the environment if missing:

  ```bash
  uv venv .venv --python 3.12
  uv pip install --python .venv/Scripts/python.exe yt-dlp faster-whisper pillow
  ```

- Environment variables: `SHORTEXTRACT_MODEL` (`tiny|base|small|medium|large-v3`, default
  `base`) changes the Whisper model. The first run downloads the model.

## 3. The five-step loop

1. **Sources** — `.venv/Scripts/python.exe context.py "<url>" --mode sources` (or the id
   of an existing folder). Extracts if needed and prints: metadata, description,
   transcript with `[m:ss]` timestamps, captions, **absolute paths of contact sheets**, a
   ready skeleton for `analysis.md`, and the writing rules.
2. **Look** — open every contact sheet with your image reader (4×4 grid, timestamp on
   each cell). If an image exceeds the size limit, downscale a temporary copy with Pillow;
   never skip a sheet.
3. **Write** — save `extracts/<id>/analysis.md` with the 7 mandatory sections, corrected
   names/numbers, timestamps scene by scene, `Estado: completo`, no `_(pendiente…)_`.
4. **Pack** — `.venv/Scripts/python.exe context.py <id> --mode pack --to en fr`. Rebuilds,
   translates, refreshes dashboard data, reviews, prints the context pack and saves
   `extracts/<id>/context.md`. Check the exit code: `0` ready, `2` fix the errors, `1`
   input failed.
5. **Answer** — use the pack in the conversation. If you packed a translation (`--lang`),
   say it is automatic. For multiple videos, add a comparison and write
   `extracts/ESTUDIO.md`.

> You can skip step 1 for a URL and jump to `--mode pack`, but then the analysis is still
> the pending template and the review will flag it (exit 2).

## 4. Command reference

### context.py (agent interface)

```bash
python context.py <url|id> [...] [options]
```

| Option | Meaning |
|---|---|
| `--mode pack` | Default. Finalize (rebuild report + meta, translate with `--to`, refresh dashboard), review and emit the reviewed pack. Saves `extracts/<id>/context.md`. |
| `--mode sources` | Emit the working material and rules to write the study. Does not rebuild, review or save. |
| `--to en fr` | Target languages (space or comma separated). Translated before packing. |
| `--lang fr` | Pack content in that language (study, transcript, captions fall back to original when missing). |
| `--json` / `--format json` | JSON output (`shortextract.context/1`). One id → object; several → `{"schema", "generated", "packages": [...]}`. |
| `--out FILE` | Write the output to a file instead of stdout. |
| `--study-from es` | Source language of `analysis.md` (default `es`). |
| `--provider google\|mymemory` | Translation provider (default `google`, falls back to the other). |
| `--force-translate` | Re-translate even when outputs are newer. |
| `--cookies-from-browser chrome` | Pass browser cookies to yt-dlp for login-gated posts. |
| `--no-build` | Skip refreshing `dashboard/public/data.json`. |
| `--list` | Markdown table: id, title, state (`lista`/`revisar`), errors, warnings, languages. |
| `--out-dir extracts` | Root folder of the video folders. |

Exit codes: `0` every input ready, `2` at least one folder has review errors (pack still
printed), `1` an input could not be resolved or extracted. Progress and rebuild logs go to
**stderr**, so stdout stays clean for Markdown/JSON parsing.

### extract.py (raw extractor)

```bash
python extract.py "<url>" ["<url>" ...] [--out extracts] [--cookies-from-browser chrome]
python extract.py --rebuild <id> [<id> ...]
```

Downloads with yt-dlp (`media/video.mp4` + raw info), captures platform captions (en/es,
never fatal), extracts 16 kHz mono audio, transcribes with faster-whisper, samples frames
every `max(1.5, duration/24)` seconds up to 24, builds 4×4 timestamped contact sheets,
writes `report.md`, `meta.json` and creates the `analysis.md` template if missing.

### translate.py (free translation)

```bash
python translate.py --to en [fr de ...] [--ids ID ...] [--force] [--study-from es]
                    [--provider google|mymemory] [--no-transcript] [--no-captions] [--list]
```

See section 10.

### dashboard/build.py · dashboard/serve.py

```bash
python dashboard/build.py                 # dashboard/public/data.json (schema 2) + extracts/INDEX.md
python dashboard/serve.py --port 8000     # serves dashboard/dist, SPA fallback, /extracts mount + /api/*
cd dashboard && bun install && bun run typecheck && bun run build && bun run dev
python -m unittest discover -s tests -v   # unit tests (stdlib unittest)
```

Local API exposed by `serve.py` (bound to `127.0.0.1`, no dependencies):

| Endpoint | Notes |
|---|---|
| `POST /api/analyze` | Body `{url, langs?}`. Validates `http(s)` URL (≤2048 chars) and up to 6 language codes. `202` with the job snapshot, `400` invalid, `429` if 3 jobs are active, `503` if the manager is not running. |
| `GET /api/jobs`, `GET /api/jobs/<id>` | Last 20 job summaries / one snapshot. |
| `GET /api/jobs/<id>/events` | SSE (`event: update`, `data: <snapshot>`), `: ping` every 15 s, closes after `done`/`error`. |
| `GET /api/health` | `{ok, jobs_active, extracts, state_file}`. |
| `GET /api/search?q=` | Searches `dashboard/public/data.json`; `q` ≥ 2 chars (else 400); results carry fields with snippets and a score. |
| `GET/POST /api/state` | Dashboard state ↔ `dashboard/data/state.json` + `extracts/<id>/notes.md`. |
| Other methods on `/api/*` | `405` JSON (`Allow: GET, HEAD, POST`). Unknown `/api/*` → `404` JSON. |

Job lifecycle (`dashboard/jobs.py`): `queued → running → awaiting_analysis → done`
(or `error`). Steps: probe, download, captions, transcribe_frames, sources, wait_analysis,
translate, finalize, review. Translations run **after** the study exists so they are not
stale. If `analysis.md` is already complete (existing video) the wait step is skipped.
Timeout for the analysis wait: 6 h. Jobs persist as `dashboard/data/jobs/<id>.json` and a
job left active by a restart becomes `error` (“interrumpido por reinicio del servidor”).
The worker never calls a shell and never launches the Freebuff CLI: the human/agent
handoff is the prompt (`job.prompt`) shown on `/nuevo`.

HTTP responses include `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`
and a Content-Security-Policy (`'self'` + inline styles + Google Fonts + `data:`/`blob:`
images/media).

## 5. Folder anatomy

```text
extracts/
├── INDEX.md              table of all videos (built by dashboard/build.py)
├── ESTUDIO.md            optional cross-video comparison (shown in Comparar)
└── <id>/
    ├── context.md        reviewed context pack (saved by context.py --mode pack)
    ├── notes.md          user notes + review checklist + watched flag (dashboard/serve.py)
    ├── analysis.md       curated study — the source of truth for content
    ├── meta.json         normalized metadata + file list
    ├── report.md         technical report + embedded analysis (generated)
    ├── media/            video.mp4, audio.wav                       (not in git)
    ├── transcript/       transcript.txt, .srt, .json (segments: start, end, text)
    ├── captions/         video.<lang>.srt platform subtitles
    ├── frames/           f_###.jpg, contact_##.jpg (timestamped 4×4 sheets)
    ├── translations/     <lang>/analysis.md, transcript.json, captions.srt
    └── raw/              video.info.json from yt-dlp                (not in git)
```

## 6. meta.json schema

| Field | Meaning |
|---|---|
| `schema_version` | `1` |
| `id`, `url`, `platform`, `title`, `description`, `uploader` | from the source (platform, upload date, raw title) |
| `duration_s` | seconds (float) |
| `upload_date` | `YYYYMMDD` or `null` |
| `stats` | `{views, likes, comments}` (may be `null`) |
| `language` | Whisper detected language code |
| `frames` | `{count, interval_s, sheets: [names]}` |
| `analysis` | `{file: "analysis.md", status: "complete" | "pending"}` |
| `files` | relative paths inside the folder |

`meta.json` is generated; never hand-edit it. `extract.py --rebuild` (or `context.py
--mode pack`) rewrites it from the raw info and `analysis.md`.

## 7. analysis.md contract

H1 title, then the header bullets (`- Video: \`<id>\` (<platform>)`, `- Autor: ...`,
`- Duración: ...`, `- Idioma detectado: ...`, `- Estado: completo`), then **exactly these
seven `##` sections** (names are checked by the review):

| Section | Must contain |
|---|---|
| `Resumen` | 2–4 sentences: what the video is, what it claims, how it ends. |
| `Transcripción limpia` | Corrected transcript (names, brands, numbers fixed against on-screen text and description). Say what you corrected. Blockquotes for quotes. If there is no voice, say so and quote on-screen text/description. |
| `Qué se ve en pantalla` | Scene by scene with timestamps (`- 00:00-00:04 ...`). Every visible text, logo, code, number and UI label. |
| `Datos y recursos extraídos` | Lists, links, tools, repos, numbers, claims, steps, hashtags, promo codes. |
| `Estructura y técnicas` | Hook, pacing, visual devices, CTA. |
| `Puntos fuertes y débiles` | Verifiable facts vs propaganda; contradictions between videos. |
| `Conclusiones y acciones` | Useful takeaways and what to verify. |

Quality bar: honest, specific, grounded; no invented facts; each section non-trivial.
The review rejects `_(pendiente…)_` markers, missing/empty sections and missing H1.
Writing in Spanish is the convention; `--study-from` only affects translation source.

## 8. Review system

`review_folder()` in `context.py` returns `{status, ok, errors, warnings, checks}`.

**Errors (block “ready”, exit 2)**

| id | Cause |
|---|---|
| `meta` | `meta.json` missing or invalid JSON |
| `analysis` | `analysis.md` missing or empty |
| `title` | no `#` H1 title |
| `sections` | one of the 7 original sections missing |
| `sections-empty` | a section has almost no text (or a translated section is empty) |
| `pending` | `_(pendiente…)_` or `Estado: pendiente` left |
| `report` | `report.md` missing |
| `frames` | no `frames/f_*.jpg` |
| `translation-*` | translated study with fewer than 7 non-empty sections, broken `transcript.json`, pending markers |

**Warnings (do not block; mention them to the user)**

`meta-*` (missing url/duration/views), `meta-title`; `report-stale` (`report.md` older than
`analysis.md` → rebuild); `translation-stale` (translation older than `analysis.md` →
`translate.py --to <lang> --force`); `sheets` (no contact sheets); `media` (no local video,
normal in a git clone); `sources` (no transcript and no captions: silent video or Whisper
failure — say so in the answer); `transcript` (no Whisper transcript, captions used);
`transcript-empty` (video without voice); `status` (header missing `Estado: completo`).

## 9. The context pack

**Markdown (`--mode pack`)** contains: header (id, platform, author, date, duration, URL,
stats, content language, translations available, review state), `## Revisión` (errors and
warnings or a clean line), `## Notas y revisión del usuario` (from `extracts/<id>/notes.md`
when it exists), `## Estudio` (full `analysis.md` in the chosen language),
`## Transcripción con marcas de tiempo`, `## Subtítulos` (when there is no transcript),
`## Fotogramas` (count, sheets, absolute sheet paths, thumbnails) and `## Archivos`
(analysis, report, meta, context, raw).

**JSON (`--json`, schema `shortextract.context/1`)** keys: `generated`, `id`, `review`,
`meta`, `platform`, `title`, `url`, `uploader`, `upload_date`, `duration_s`,
`duration_label`, `stats`, `content_language`, `available_languages`, `translations`
(`{lang: {study?, transcript?, captions?}}`), `study` (`{language, translated, title,
sections, markdown}`), `transcript` (`{language, translated, segments}` or `null`),
`captions` (`{language, translated, tag, cues}` or `null`), `user_notes` (text of
`notes.md` or `""`), `frames` (`{count, sheets, sheet_paths_abs, thumbnails}`),
`files` (absolute paths).

**Size tip:** the pack repeats the study plus the timed transcript. For long videos choose
one language (`--lang`), or read `analysis.md` directly and use the pack only for review
and transcript.

## 10. Translation system

- **Free, no API key, stdlib only.** Primary: Google Translate public web endpoint
  (`translate_a/single`, POST). Fallback: MyMemory public API (420-byte chunks, slower,
  lower quality). Both are free public services, not official guaranteed APIs.
- **What is translated:** `analysis.md` (source `--study-from`, default `es`),
  `transcript.json` (from its own Whisper language, timestamps preserved),
  `captions.srt` (from the caption language, timestamps preserved). Content already in the
  target language is skipped.
- **Markdown safety:** inline code, URLs, link URLs and timestamps are protected with
  `@@n@@` placeholders; code fences are not translated; blank lines are preserved; a
  post-fix repairs glued markers (`#Title` → `# Title`).
- **Caching:** an output is skipped when it is newer than its source; use `--force` to redo.
- **Dashboard:** language selector on the video page and in Ajustes; transcript/subtitle
  lines show the original underneath; preference saved in `localStorage`
  (`shortextract:prefs.contentLang`).

## 11. Dashboard (brief)

`dashboard/build.py` converts `extracts/` into `dashboard/public/data.json` (schema 2):
`stats`, `platforms`, `videos[]` (metadata, summary, HTML `sections`, `transcript`,
`captions`, `translations`, `context`/`notes` links when those files exist,
frames/video URLs), `docs[]` (`ESTUDIO.md`). React 19 + Vite 8 + Tailwind 4 app
(`dashboard/src/`). Pages: Resumen, Videos (URL filters, columns, CSV), Nuevo (`/nuevo`:
local job form + live timeline + copyable agent prompt), Buscar (`/buscar?q=`: global
search with highlighted snippets), Video (`/videos/:id`: player, tabs, click-to-seek,
lightbox, notes, checklist, language selector, `?t=<seconds>` deep links, transcript
filter, links to `context.md`/`notes.md`), Comparar, Ajustes. `dashboard/serve.py`
serves `dist/` with SPA fallback and mounts `/extracts`; it also hosts the local API
(section 4). Shortcuts add `g n` (Nuevo), `g b` (Buscar) and `/` now opens `/buscar`.
Commands: `bun run typecheck`, `bun run build`, `bun run dev` (no API in dev mode).
Never run `template apply` on this folder.

**Physical persistence:** the dashboard saves notes, checklist, watched, columns and
preferences through `GET/POST /api/state` (implemented in `dashboard/serve.py`):
`dashboard/data/state.json` holds the full state and every save exports each video's
notes, checklist and watched flag to `extracts/<id>/notes.md` (the file is removed when
the video has no notes/review left). On load the server state wins over the browser's
`localStorage`; if `state.json` is empty the current browser state is written to disk.
`bun run dev` has no API, so localStorage is the fallback while developing the frontend.
Stop the server before editing `state.json` by hand.

## 12. Recipes

**New URL, full loop**

```bash
.venv/Scripts/python.exe context.py "<url>" --mode sources
# read the contact sheets listed in the output, write extracts/<id>/analysis.md
.venv/Scripts/python.exe context.py <id> --mode pack --to en fr
```

**Re-review an existing folder**

```bash
.venv/Scripts/python.exe context.py <id> --mode pack --no-build
.venv/Scripts/python.exe context.py --list
```

**Packed in French, JSON, to a file**

```bash
.venv/Scripts/python.exe context.py <id> --mode pack --lang fr --json --out /tmp/pack.json
```

**Several videos at once**

```bash
.venv/Scripts/python.exe context.py id1 id2 id3 --mode pack > context_all.md
```

**Translation only**

```bash
.venv/Scripts/python.exe translate.py --to de it --ids <id>
.venv/Scripts/python.exe dashboard/build.py
```

**Login-gated reel**

```bash
.venv/Scripts/python.exe context.py "<url>" --mode sources --cookies-from-browser chrome
```

## 13. Troubleshooting

- **`no existe el video ni la carpeta`** (exit 1): wrong id; run `context.py --list`.
- **Whisper fails / low RAM**: set `SHORTEXTRACT_MODEL=tiny`; pipeline continues with
  captions and frames; write the study and state the transcript is missing (review warns).
- **Silent video**: no transcript and no captions is a warning, not an error; base the
  study on frames and the description.
- **No platform captions**: YouTube may answer HTTP 429; not fatal (Whisper still runs).
- **Download fails**: private/region-locked post → `--cookies-from-browser`; check the URL.
- **Translation errors / slow**: retry later or `--provider mymemory`; check your network;
  force one language with `--ids`.
- **Context pack too long**: use `--lang` for one language, or read `analysis.md` + the
  timed transcript separately.
- **Stale warnings**: `report-stale` → `context.py <id> --mode pack` (rebuilds);
  `translation-stale` → `context.py <id> --mode pack --force-translate` or
  `translate.py --to <lang> --force`.
- **Windows**: run from the project root; Python opens paths relative to it. In Git Bash use
  forward slashes. Console output is forced to UTF-8 by `context.py` and `translate.py`.

## 14. Internals & extension points

- `extract.py`: `process(url, out_dir, cookies)`, `build_report(...)`, `rebuild(outdir)`,
  `extract_frames(video, outdir, duration)`, `transcribe(video, outdir)`.
- `translate.py`: `translate_markdown(md, sl, tl)`, `translate_segments(...)`,
  `translate_video(vd, targets, study_from, provider, force, do_transcript, do_captions)`.
- `context.py`: `review_folder(vd)`, `build_pack(vd, review, lang)`,
  `pack_to_markdown(pack)`, `sources_to_markdown(vd, review, lang)`, `ingest`,
  `resolve`, `rebuild`, `translate_folder`, `build_dashboard`.
- To add a language to the translations menu: `translate.py` accepts any Google code;
  add a friendly name to `LANGS` in `translate.py` and `LANG_NAMES` in
  `dashboard/src/data.ts`.
- To change the review contract: edit `REQUIRED_SECTIONS` / `_check_analysis()` in
  `context.py` and keep `AGENTS.md` and this guide in sync.
- Agent entry points in this repo: `AGENTS.md` (universal), `llms.txt` (LLM index),
  `GEMINI.md` (Gemini CLI), `.agents/skills/shortextract/SKILL.md` (Freebuff),
  `.claude/skills/shortextract/SKILL.md` (Claude Code).

## 15. File map

```text
extract.py               extractor
_transcribe_worker.py    Whisper worker (subprocess)
translate.py             free translator (study, transcript, captions)
context.py               agent interface: ingest, review, context pack
tests/                   stdlib unittest suite (context, translate, serve, jobs)
.github/workflows/ci.yml Python tests + dashboard typecheck/build
requirements.txt         yt-dlp, faster-whisper, pillow
AGENTS.md                agent contract (universal)
GEMINI.md                Gemini CLI pointer
llms.txt                 LLM documentation index
docs/AGENT_GUIDE.md      this manual
.agents/skills/          Freebuff skill
.claude/skills/          Claude Code skill
dashboard/               React dashboard (src/, build.py, serve.py, jobs.py, README.md)
dashboard/data/state.json dashboard UI state (notes, checklist, watched, prefs, columns)
extracts/                 per-video folders + INDEX.md + ESTUDIO.md
```
