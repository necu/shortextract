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
3. **Build the dashboard data** (`dashboard/build.py`): converts every folder
   into `dashboard/public/data.json` and regenerates `extracts/INDEX.md`.
   Re-running does not overwrite a curated `analysis.md`.
4. **Explore** (`dashboard/serve.py`): serves the built dashboard with deep
   links and mounts `extracts/` so images and videos load.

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

### Run the dashboard

```bash
cd dashboard
bun install
bun run build          # typecheck: bun run typecheck · dev server: bun run dev
cd ..
.venv/Scripts/python.exe dashboard/serve.py --port 8000
```

Open <http://127.0.0.1:8000/>.

### Dashboard sections

- **Resumen**: KPIs (videos, total duration, frames, views), platform filter,
  gallery of covers, bars by platform and a table of the latest videos.
- **Videos**: search, filters by platform, status and language kept in the URL,
  column chooser, sorting and CSV export.
- **Video** (`/videos/<id>`): scrolling study page with player, tabs for the
  study, transcript, subtitles, frames and metadata, click-to-seek, lightbox,
  notes, checklist, copy summary and links to the original files.
- **Comparar**: two to four videos side by side, shared metrics and the
  comparative `ESTUDIO.md`.
- **Ajustes**: preferences, local data reset and pipeline info.

Shortcuts: `g o` summary, `g v` videos, `g c` compare, `g s` settings, `/`
search, `t` theme, `?` help. Preferences, notes, checks and column choices live
in `localStorage` under `shortextract:*`.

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
    └── raw/                     yt-dlp info json              (not committed)
```

## Tech stack

- **Python 3.11+**: `yt-dlp`, `faster-whisper`, `Pillow` and stdlib only.
- **Dashboard**: React 19, Vite 8, Tailwind CSS 4, Motion, Lucide, TypeScript.
  The visual language comes from the Freebuff **Customer health** dashboard
  template, adapted to a video archive.
- **Skill**: `.agents/skills/shortextract/SKILL.md` documents the pipeline so
  an agent can run it end to end.

## Sample data in this repository

`extracts/` ships six real analyses (Facebook, Instagram, TikTok and YouTube)
with their frames, transcripts, captions and reports so the dashboard works
right away. Videos and audio are **not** committed to keep the repository
small: the player shows a notice instead. Run `extract.py` on the same URL to
download the media again, then `dashboard/build.py` to refresh `data.json`.

## Notes and limitations

- Use it on content you are allowed to download and analyze, and respect each
  platform's terms. Some posts need `--cookies-from-browser`.
- Whisper runs locally; with little RAM it may be skipped and the platform
  captions are used instead. The rest of the pipeline still works.
- Internal names in the code follow the Freebuff template's style; all
  comments and notes in the dashboard are written for this project.
- Tested on Windows 11 with Git Bash and Python 3.12; the Python code is
  cross-platform.

## License

[MIT](LICENSE) © 2027 necu
