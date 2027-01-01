# shortextract · instructions for AI agents

This file is for any AI coding agent (Freebuff, Claude Code, Codex, Cursor, Gemini CLI,
Windsurf, …). Read it before touching the project. It tells you how to turn a reel, Short,
TikTok or video URL into a structured, reviewed folder that you can use in the conversation.

Deep manual (read once to become an expert): [docs/AGENT_GUIDE.md](docs/AGENT_GUIDE.md).
Freebuff skill: [.agents/skills/shortextract/SKILL.md](.agents/skills/shortextract/SKILL.md).
Claude Code skill: [.claude/skills/shortextract/SKILL.md](.claude/skills/shortextract/SKILL.md).

## What this project does

`shortextract` takes a video URL and builds `extracts/<id>/` with the video, a Whisper
transcript, platform captions, timestamped frames and contact sheets, a technical
`report.md`, a curated `analysis.md` (7 sections) and optional free translations. A React
dashboard (`dashboard/`) shows everything.

Tool: `.venv/Scripts/python.exe <script>.py` on Windows, `.venv/bin/python <script>.py` on
macOS/Linux (the rest of this file uses the Windows form).

## Golden rules

1. **Never invent content.** Every name, number, link and timestamp must come from the
   transcript, the description or the frames.
2. **Read every contact sheet** before writing `analysis.md`. They are images; open them
   with your image-reading tool (downscale a copy into the temp folder if one is too big).
3. **Use `context.py`** as the interface. It extracts, translates, rebuilds, validates and
   returns the reviewed context pack. Do not hand-edit `meta.json` or `report.md`.
4. **Keep `analysis.md` in the 7-section format** and remove every `_(pendiente…)_`.
5. **Check the exit code** of `context.py`: `0` = reviewed and ready, `2` = needs work,
   `1` = the input failed (bad URL/id, download error).
6. Do not commit downloads or media; only text and frames belong in git.

## Workflow (URL → reviewed context in the conversation)

### 1. Get the sources (also extracts if you pass a URL)

```bash
.venv/Scripts/python.exe context.py "<url>" --mode sources
```

This downloads the video, transcribes with Whisper, gets platform captions, samples frames,
and prints a **sources pack** (Markdown): metadata, transcript with timestamps, captions,
absolute paths to the contact sheets, the `analysis.md` skeleton and the writing rules.
For an existing folder use the folder name instead of the URL (e.g. `Y8IJi7iP5vk`).
Add `--to en fr` to translate the material first; use `--json` for machine-readable output.

### 2. Study the video

Read **all** contact sheets listed in the pack (and the transcript). For each sheet, note
what is on screen with its timestamp, every visible text/logo/code/number, and match it to
the transcript.

### 3. Write `extracts/<id>/analysis.md`

Use the skeleton printed by step 1. The seven `##` headings are mandatory (exact names):
`Resumen`, `Transcripción limpia`, `Qué se ve en pantalla`, `Datos y recursos extraídos`,
`Estructura y técnicas`, `Puntos fuertes y débiles`, `Conclusiones y acciones`.
Set `Estado: completo`. Section rules are in the sources pack and in
[docs/AGENT_GUIDE.md#analysismd-contract](docs/AGENT_GUIDE.md).

### 4. Finalize and get the reviewed context pack

```bash
.venv/Scripts/python.exe context.py <id> --mode pack --to en fr
```

This command:

- rebuilds `report.md` and `meta.json` from the curated study;
- translates the study, transcript and captions (if `--to` is given; free, no key);
- refreshes `dashboard/public/data.json`;
- runs the **review** (errors and warnings, see below);
- prints the **context pack** (Markdown by default, `--json` for JSON) and saves the same
  Markdown to `extracts/<id>/context.md`.

The pack is what you paste/use in the conversation: header, review result, user notes
(from `extracts/<id>/notes.md` if any), full study, timed transcript, captions, frame
paths and file paths. Choose a translated version with `--lang fr` (or keep the original
with no `--lang`).

### 5. Answer the user

Give the study in the user's language: short summary, cleaned transcript or key points with
timestamps, everything on screen and all extracted data, analysis (structure, techniques,
strengths/weaknesses, actions). For several links, compare them and store the comparison
in `extracts/ESTUDIO.md`.

## Command reference

| Command | What it does |
|---|---|
| `context.py --list` | Table of every video with review state (`lista` / `revisar`), errors, warnings and languages. |
| `context.py <url\|id> --mode sources` | Extract (if URL) and print the material + rules to write the study. |
| `context.py <url\|id> --mode pack` | Default mode. Rebuild, translate with `--to`, validate, return pack, save `context.md`. |
| `context.py <id> --mode pack --lang fr` | Pack using the French translation. |
| `context.py <id> --json` | Machine-readable context pack (`shortextract.context/1`). |
| `context.py <id> --out file.md` | Write the output to a file instead of stdout. |
| `context.py <id> --no-build` | Do not refresh `dashboard/public/data.json`. |
| `extract.py "<url>"` | Raw extractor: download, transcribe, captions, frames, report, template. |
| `extract.py --rebuild <id>` | Regenerate `report.md` and `meta.json` only. |
| `translate.py --to en fr` | Free translation of study, transcript and captions (`--force`, `--ids`, `--list`). |
| `dashboard/build.py` | Regenerate `dashboard/public/data.json` and `extracts/INDEX.md`. |
| `dashboard/serve.py --port 8000` | Serve the built dashboard at http://127.0.0.1:8000/ plus the local API (`/api/state`, `/api/analyze`, `/api/jobs`, `/api/search`, `/api/health`). |
| `python -m unittest discover -s tests -v` | Run the unit tests (stdlib `unittest`, no extra deps). |

Useful flags for `context.py`: `--study-from es` (language of `analysis.md`),
`--provider google|mymemory`, `--force-translate`, `--format md|json`, `--out PATH`,
`--cookies-from-browser chrome`, `--out-dir extracts`.

## Review: what “ready” means

`context.py --mode pack` (and `--list`) runs `review_folder()`.

**Errors (block “ready”, exit code 2):**
- `meta.json` missing or invalid JSON;
- `analysis.md` missing, without H1 title, missing one of the 7 sections, with empty
  sections, or with `_(pendiente…)_` / `Estado: pendiente`;
- `report.md` missing;
- no frames (`frames/f_*.jpg`);
- a translation file malformed (translated study with fewer than 7 non-empty sections,
  broken `transcript.json`, pending markers).

**Warnings (do not block, report them to the user):**
- `report.md` or a translation older than `analysis.md` (rebuild / translate `--force`);
- no contact sheet; no local video (normal in a git clone);
- no transcript and no captions (silent video or Whisper failure — say so);
- missing URL, duration or view stats in `meta.json`.

Exit codes: `0` all inputs ready, `2` some folder has errors (the pack is still printed so
you can fix the issues), `1` an input could not be resolved/extracted.

## Folder layout (per video)

```text
extracts/<id>/
  context.md            reviewed context pack (saved by context.py --mode pack)
  notes.md              user notes + review checklist + watched flag (written by
                        dashboard/serve.py from dashboard/data/state.json)
  analysis.md           curated study, 7 sections (the source of truth)
  meta.json             normalized metadata: id, url, platform, uploader, duration_s,
                        upload_date, stats{views,likes,comments}, language, frames{count,
                        interval_s,sheets}, analysis{file,status}, files[]
  report.md             technical report + embedded analysis (generated)
  media/video.mp4       downloaded video, media/audio.wav 16 kHz mono   (not in git)
  transcript/           transcript.txt, transcript.srt, transcript.json (segments: start,end,text)
  captions/             video.<lang>.srt platform subtitles
  frames/               f_###.jpg + contact_##.jpg (4×4 timestamped sheets)
  translations/<lang>/  analysis.md, transcript.json, captions.srt (from translate.py)
  raw/video.info.json   yt-dlp metadata (not in git)
```

`extracts/INDEX.md` lists every video. `extracts/ESTUDIO.md` is an optional multi-video
comparison. `dashboard/public/data.json` is the dataset the web app loads.

## Translation

```bash
.venv/Scripts/python.exe translate.py --to en fr pt   # study (es→x), transcript (own lang→x), captions
```

Free, no API key, stdlib only: Google Translate public endpoint, MyMemory fallback.
Outputs: `translations/<lang>/analysis.md` (section names translated too), `transcript.json`
(keeps `start`/`end`), `captions.srt` (keeps timestamps). Existing files are skipped unless
`--force`. `--list` prints language codes. The dashboard has a language selector on the
video page and in Ajustes.

## Dashboard and repo checks

```bash
.venv/Scripts/python.exe dashboard/build.py       # data.json + INDEX.md
.venv/Scripts/python.exe dashboard/serve.py --port 8000
cd dashboard && bun install && bun run typecheck && bun run build   # after frontend changes
```

All UI state lives in physical files: `dashboard/data/state.json` (global preferences,
notes, checklist, watched, columns) and `extracts/<id>/notes.md` (per-video notes and
review), written by `dashboard/serve.py` through `/api/state`. The browser
(`localStorage`) is only a backup. Do not edit `state.json` while the server is running;
prefer the dashboard or a fixed JSON `POST /api/state`.

Screenshots and README are at the repo root. Do not run `template apply` on this folder.

## Local web analysis (page `/nuevo`) and search

`dashboard/serve.py` starts a job manager (`dashboard/jobs.py`). `POST /api/analyze`
with `{"url": "https://…", "langs": ["en"]}` queues a job (max 3 active, one worker):
probe → download → captions → transcribe/frames → prompt for the agent → wait for
`extracts/<id>/analysis.md` → translations → rebuild + dashboard data + `context.md` →
review. Progress is streamed over SSE at `/api/jobs/<id>/events`; snapshots live in
`dashboard/data/jobs/<id>.json` (git-ignored). When the job reaches `awaiting_analysis`,
a human copies the prompt into Freebuff (or any agent) or writes `analysis.md` directly;
the job detects the file and finishes. **Never launch or automate the Freebuff CLI from
the server** (interactive + terms require a human present). If a job was interrupted by
a server restart it is marked `error` on load.

`GET /api/search?q=` searches `dashboard/public/data.json` (titles, summaries, studies,
transcripts, subtitles; case/accent-insensitive, all terms must appear in the video) and
`/buscar?q=` renders it. The agent workflow is unchanged: `context.py` remains the
canonical path (`context.md`, `notes.md`, `review_folder`).

## Unit tests and CI

```bash
.venv/Scripts/python.exe -m unittest discover -s tests -v
```

`tests/` uses only the standard library and temporary folders (never touches the real
`extracts/` or `state.json`; no network, Whisper or FFmpeg). `.github/workflows/ci.yml`
runs these tests on Ubuntu and `bun install --frozen-lockfile && bun run typecheck &&
bun run build` in `dashboard/` on every push to `main` and pull request.

## Troubleshooting

- **Whisper fails / low RAM**: set `SHORTEXTRACT_MODEL=tiny`; the pipeline still returns
  captions and frames. Write the study from those and say the transcript is missing.
- **No transcript and no captions** (silent reel): valid; the study is based on frames. The
  review emits a warning, not an error.
- **Captions missing**: YouTube may rate-limit (HTTP 429); not fatal.
- **Platform asks for login**: add `--cookies-from-browser chrome` (or edge/firefox).
- **Translation slow or rate-limited**: the fallback MyMemory is slower and lower quality;
  retry later or translate fewer videos with `--ids`.
- **Context pack too big for the context window**: prefer `--lang` for one language and
  read `analysis.md` directly; the pack repeats the study plus the timed transcript.
- **Windows paths**: run from the project root; Python opens paths relative to it. Use
  Git Bash syntax; `.venv/Scripts/python.exe` is the venv interpreter.

## Files you may read to learn more

- `docs/AGENT_GUIDE.md` — full expert manual (commands, schemas, workflows, recipes).
- `.agents/skills/shortextract/SKILL.md` — Freebuff skill (canonical pipeline steps).
- `dashboard/README.md` — frontend app notes.
- `README.md` — public project page.
