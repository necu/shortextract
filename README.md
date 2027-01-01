<p align="center">
  <strong>shortextract</strong><br>
  Turn any reel, Short or TikTok into a timestamped, visual study.
</p>

<p align="center">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white">
  <img alt="React 19" src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black">
  <img alt="Vite 8" src="https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white">
  <img alt="Tailwind CSS 4" src="https://img.shields.io/badge/Tailwind_CSS-4-06B6D4?logo=tailwindcss&logoColor=white">
  <img alt="License MIT" src="https://img.shields.io/badge/License-MIT-8A8F98">
</p>

![shortextract dashboard overview](docs/screenshots/overview.png)

## For AI agents

Any coding agent (**Freebuff**, **Claude Code**, **Codex**, **Cursor**, **Gemini CLI**, …)
can run this project with one command and get a reviewed context pack back:

```bash
# 1. material + rules to study the video (extracts it if you pass a URL)
.venv/Scripts/python.exe context.py "<url>" --mode sources
# 2. the agent reads the contact sheets and writes extracts/<id>/analysis.md
# 3. rebuild, translate, validate and return the reviewed context pack
.venv/Scripts/python.exe context.py <id> --mode pack --to en fr
```

`--mode pack` validates the folder, refreshes the dashboard data, prints the context pack
(Markdown, or JSON with `--json`) and saves it as `extracts/<id>/context.md`. Exit codes:
`0` ready, `2` review errors, `1` bad input. `context.py --list` shows every video and
its review state.

Where agents learn the project:

- [`AGENTS.md`](AGENTS.md) — universal agent contract (golden rules, workflow, commands, review).
- [`docs/AGENT_GUIDE.md`](docs/AGENT_GUIDE.md) — full expert manual (schemas, recipes, internals).
- [`llms.txt`](llms.txt) — short documentation index for LLMs.
- [`.agents/skills/shortextract/SKILL.md`](.agents/skills/shortextract/SKILL.md) (Freebuff) · [`.claude/skills/shortextract/SKILL.md`](.claude/skills/shortextract/SKILL.md) (Claude Code) · [`GEMINI.md`](GEMINI.md) (Gemini CLI).

## What is shortextract?

shortextract takes a short video URL (Facebook, Instagram, TikTok, YouTube Shorts, X)
and turns it into a folder of structured, reusable knowledge:

- the **video and audio**, downloaded locally;
- a **Whisper transcript** (`.txt`, `.srt`, `.json`) and the **platform captions**;
- **frames every 1.5 s** with timestamped **contact sheets**;
- a normalized `meta.json` and a technical `report.md`;
- a curated **`analysis.md`** with seven sections: summary, clean transcript,
  what happens on screen, extracted data, structure and techniques, strengths
  and weaknesses, conclusions and actions;
- an optional **free translation** of the study, transcript and subtitles into
  any language supported by Google Translate (no API key);
- a **dashboard** that shows every video, its full study, its transcript, its
  subtitles and its frames, plus a side-by-side comparison.

No invented data: every number and timestamp comes from the extracted files.

## Screenshots

| Video study | Compare |
|---|---|
| ![Video study page](docs/screenshots/video-detail.png) | ![Compare page](docs/screenshots/compare.png) |

The video page is a full scrolling page: sticky player, tabs (Estudio,
Transcripción, Subtítulos, Fotogramas, Datos), click a transcript line to seek,
frame lightbox, notes and a review checklist. The dashboard follows a warm
editorial dark theme with a light mode, keyboard shortcuts and a guide.

## How it works

```text
URL ──▶ extract.py ──▶ extracts/<id>/ ──▶ agent reads frames + transcript ──▶ analysis.md
                         │                                                   │
                         │             translate.py --to en fr pt ──▶ translations/<lang>/
                         │                                                   │
                         └──────────▶ dashboard/build.py ◀─────────────────┘
                                          │
                                          ├─▶ dashboard/public/data.json
                                          ├─▶ extracts/INDEX.md
                                          └─▶ React dashboard (dashboard/)
```

1. **Extract** (`extract.py`): downloads with `yt-dlp`, extracts 16 kHz mono
   audio, transcribes with `faster-whisper` (model `base` by default,
   `SHORTEXTRACT_MODEL` to change it), fetches platform subtitles, samples
   frames every 1.5 s (up to 24) and builds 4 × 4 timestamped contact sheets.
2. **Study**: the agent (with the skill in `.agents/skills/shortextract/`)
   reads the contact sheets and the transcript and writes `analysis.md`.
3. **Translate** (`translate.py`, optional): translates the study, the
   transcript and the captions into other languages for free (Google Translate
   public endpoint, MyMemory as fallback, no API key) and saves them under
   `extracts/<id>/translations/<lang>/`.
4. **Build the dashboard data** (`dashboard/build.py`): converts every folder
   (including translations) into `dashboard/public/data.json` and regenerates
   `extracts/INDEX.md`. Re-running does not overwrite a curated `analysis.md`.
5. **Explore** (`dashboard/serve.py`): serves the built dashboard with deep
   links and mounts `extracts/` so images and videos load.

For agents, `context.py --mode pack` runs steps 3–4, validates the folder and returns
the reviewed pack; `context.py --mode sources` returns the material to write the study.

## Quick start

Requirements: Python 3.11+, [Bun](https://bun.sh) 1.2+, `ffmpeg` on your `PATH`.

```bash
# 1. Python environment
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt  # macOS / Linux
```

### Analyze a video

```bash
# download, transcribe, extract frames (creates extracts/<id>/)
.venv/Scripts/python.exe extract.py "https://www.youtube.com/shorts/XXXXXXXXXXX"

# optional: pass browser cookies for posts that need a session
.venv/Scripts/python.exe extract.py "<url>" --cookies-from-browser chrome

# regenerate meta.json and report.md from existing files
.venv/Scripts/python.exe extract.py --rebuild extracts/<id>
```

Then ask your coding agent (the skill is in `.agents/skills/shortextract/`) to
study the video, or write `extracts/<id>/analysis.md` yourself. After that,
rebuild the dashboard data:

```bash
.venv/Scripts/python.exe dashboard/build.py
```

### Agent loop (reviewed context pack)

```bash
# 1) extract (if URL) and get the sources + rules
.venv/Scripts/python.exe context.py "<url>" --mode sources
# 2) write extracts/<id>/analysis.md with your agent (7 sections, Estado: completo)
# 3) finalize: rebuild + translate + validate + context pack
.venv/Scripts/python.exe context.py <id> --mode pack --to en fr

# review state of every video
.venv/Scripts/python.exe context.py --list
# JSON pack, translated to French, to a file
.venv/Scripts/python.exe context.py <id> --mode pack --lang fr --json --out pack.json
```

### Translate the content (free, no API key)

```bash
# study (analysis.md, Spanish by default) + transcript + platform captions
.venv/Scripts/python.exe translate.py --to en fr pt de

# only some videos, or translate again
.venv/Scripts/python.exe translate.py --to en --ids Y8IJi7iP5vk
.venv/Scripts/python.exe translate.py --to en --force

# list common language codes
.venv/Scripts/python.exe translate.py --list

# make the new languages appear in the dashboard
.venv/Scripts/python.exe dashboard/build.py
```

`translate.py` uses only the Python standard library and two free public
endpoints: the Google Translate web endpoint (fast, good quality, keeps
Markdown headings, lists, tables, links, code and timestamps) and MyMemory as
automatic fallback. Output goes to `extracts/<id>/translations/<lang>/`:

- `analysis.md` — the curated study (`--study-from es` by default);
- `transcript.json` — the Whisper transcript translated from its own language;
- `captions.srt` — the platform captions translated from their language.

Existing files are skipped unless you pass `--force`. If the content is
already in the target language it is not translated again. On the video page
a **language selector** switches study, transcript and subtitles; transcript
and subtitle lines show the original text underneath. The same selector is in
**Ajustes**, and the preference is saved in the browser.

### Run the dashboard

```bash
cd dashboard
bun install
bun run build          # typecheck: bun run typecheck · dev server: bun run dev
cd ..
.venv/Scripts/python.exe dashboard/serve.py --port 8000
```

Open <http://127.0.0.1:8000/>.

### Analyze a video from the web (local)

With `dashboard/serve.py` running, open <http://127.0.0.1:8000/nuevo>, paste a URL,
pick optional translation languages and press **Analizar**. The server queues a local
job (`dashboard/jobs.py`), runs download → captions → Whisper/frames → prompt building
in one worker and shows every step live (SSE at `/api/jobs/<id>/events`). When the video
is ready, the page gives you a **copyable prompt**: paste it into Freebuff (or any
agent) or write `extracts/<id>/analysis.md` yourself. The job watches that file and,
when it appears, rebuilds the report, runs translations, refreshes the dashboard data
and finishes with the review result. The CLI of Freebuff is **not** launched
automatically (it is interactive and its terms require a human present); the handoff is
explicit. `bun run dev` has no API: use `serve.py` for this page.

Other local API endpoints (all on `127.0.0.1`, no dependencies):

| Endpoint | Purpose |
|---|---|
| `POST /api/analyze` `{url, langs?}` | Queue a job (202). 400 invalid input, 429 when 3 jobs are active. |
| `GET /api/jobs`, `GET /api/jobs/<id>` | Recent jobs and one job snapshot. |
| `GET /api/jobs/<id>/events` | Server-Sent Events with progress updates; closes on `done`/`error`. |
| `GET /api/health` | `{ok, jobs_active, extracts, state_file}`. |
| `GET /api/search?q=` | Full-text search (titles, summaries, studies, transcripts, subtitles; ignores case and accents). |
| `GET/POST /api/state` | Dashboard state persisted to `dashboard/data/state.json`. |

Jobs are stored as JSON in `dashboard/data/jobs/` (ignored by git); a job interrupted
by a server restart is marked as an error instead of staying “running” forever.
Responses carry `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` and a
strict Content-Security-Policy compatible with the app and Google Fonts.

### Tests

```bash
.venv/Scripts/python.exe -m unittest discover -s tests -v
```

35 standard-library tests cover the review rules, markdown/translation repairs, the
`/api/state` persistence, HTTP Range and security headers, search, and the job manager
(full flow with mocked extractor, interrupted jobs, review errors). GitHub Actions runs
these tests and the dashboard typecheck/build on every push (`.github/workflows/ci.yml`).

### Dashboard sections

- **Resumen**: KPIs (videos, total duration, frames, views), platform filter,
  gallery of covers, bars by platform and a table of the latest videos.
- **Videos**: search, filters by platform, status and language kept in the URL,
  column chooser, sorting and CSV export.
- **Nuevo** (`/nuevo`): local analysis form with live step timeline, copyable agent
  prompt and recent jobs (requires `dashboard/serve.py`).
- **Buscar** (`/buscar?q=`): global search over titles, studies, transcripts and
  subtitles with highlighted snippets.
- **Video** (`/videos/<id>`): scrolling study page with player, tabs for the
  study, transcript, subtitles, frames and metadata, click-to-seek, lightbox,
  notes, checklist, copy summary, links to the original files and a language
  selector for translated content (study, transcript and subtitles).
  Deep links accept `?t=<seconds>` (e.g. `/videos/<id>?t=12`) and the URL follows
  every seek; the transcript tab has a live filter (ignores case and accents) and
  the Datos tab links to `context.md` and `notes.md` when they exist.
- **Comparar**: two to four videos side by side, shared metrics and the
  comparative `ESTUDIO.md`.
- **Ajustes**: preferences, local data reset and pipeline info.

Shortcuts: `g o` summary, `g v` videos, `g n` nuevo, `g b` buscar, `g c` compare,
`g s` settings, `/` search, `t` theme, `?` help. Preferences, notes, review checklist, watched flags
and column choices are saved to **physical files** by `dashboard/serve.py`:
`dashboard/data/state.json` for the global state and `extracts/<id>/notes.md` for
each video's notes and review. `localStorage` (`shortextract:*`) stays as a
browser backup, and the context pack includes the notes of each video.

## Output layout

```text
extracts/
├── INDEX.md                     index of every analyzed video
├── ESTUDIO.md                   optional cross-video study
└── <id>/
    ├── meta.json                normalized metadata (numbers, URLs, formats)
    ├── report.md                technical report with the analysis embedded
    ├── analysis.md              curated study (kept on re-runs)
    ├── media/                   video.mp4, audio.wav          (not committed)
    ├── transcript/              transcript.txt / .srt / .json
    ├── captions/                platform subtitles (.srt)
    ├── frames/                  f_###.jpg + contact_##.jpg
    ├── translations/<lang>/     analysis.md, transcript.json, captions.srt
    ├── context.md               reviewed context pack       (context.py --mode pack)
    ├── notes.md                 dashboard notes + review    (written by serve.py)
    └── raw/                     yt-dlp info json              (not committed)
```

## Tech stack

- **Python 3.11+**: `yt-dlp`, `faster-whisper`, `Pillow` and stdlib only
  (`translate.py` and `context.py` need no extra package).
- **Dashboard**: React 19, Vite 8, Tailwind CSS 4, Motion, Lucide, TypeScript.
  The visual language comes from the Freebuff **Customer health** dashboard
  template, adapted to a video archive.
- **Skill**: `.agents/skills/shortextract/SKILL.md` documents the pipeline so
  an agent can run it end to end.
- **Tests / CI**: `tests/` with stdlib `unittest`; GitHub Actions workflow in
  `.github/workflows/ci.yml` (Python tests + Bun typecheck/build).

## Sample data in this repository

`extracts/` ships six real analyses (Facebook, Instagram, TikTok and YouTube)
with their frames, transcripts, captions, reports and translations (the study
in English, French and Portuguese; transcripts in Spanish, French and
Portuguese) so the dashboard works right away. Videos and audio are **not**
committed to keep the repository small: the player shows a notice instead. Run
`extract.py` on the same URL to download the media again, then
`dashboard/build.py` to refresh `data.json`.

## Notes and limitations

- Use it on content you are allowed to download and analyze, and respect each
  platform's terms. Some posts need `--cookies-from-browser`.
- Whisper runs locally; with little RAM it may be skipped and the platform
  captions are used instead. The rest of the pipeline still works.
- Translations are automatic machine translation (free public endpoints, no
  key). They are fast and free, but can make mistakes and may be rate-limited;
  the original text stays one click away in the language selector.
- Internal names in the code follow the Freebuff template's style; all
  comments and notes in the dashboard are written for this project.
- Tested on Windows 11 with Git Bash and Python 3.12; the Python code is
  cross-platform.

## License

[MIT](LICENSE) © 2027 necu
