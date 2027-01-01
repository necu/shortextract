---
name: shortextract
description: Extract all information from a reel or short video (Facebook, Instagram, TikTok, YouTube Shorts, X, etc.) given a URL and return a reviewed, structured context pack. Downloads the video, transcribes the audio, gets platform captions, builds timestamped contact sheets, writes a curated 7-section study, optionally translates it for free and validates the folder. Use whenever the user shares a reel/short/video link and wants it watched, transcribed, analyzed, studied, summarized, translated or turned into reusable context.
---

# shortextract (Claude Code skill)

Canonical pipeline and rules: read `.agents/skills/shortextract/SKILL.md` in the project
root. Deep manual: `docs/AGENT_GUIDE.md`. Agent contract: `AGENTS.md`.

Use the project virtualenv from the project root: `.venv/Scripts/python.exe <script>.py`
on Windows, `.venv/bin/python <script>.py` on macOS/Linux.

## Workflow

1. **Sources** — get the material and the rules:

   ```bash
   .venv/Scripts/python.exe context.py "<url>" --mode sources
   ```

   The pack lists metadata, the transcript with timestamps, captions and the **absolute
   paths of the contact sheets**. For an existing folder pass its id (`Y8IJi7iP5vk`).

2. **Read every contact sheet** (use the Read tool on the image paths; downscale a copy
   into the system temp folder if an image is too large for the limit).

3. **Write** `extracts/<id>/analysis.md` using the skeleton from the pack. Mandatory
   `##` headings, exact names: `Resumen`, `Transcripción limpia`,
   `Qué se ve en pantalla`, `Datos y recursos extraídos`, `Estructura y técnicas`,
   `Puntos fuertes y débiles`, `Conclusiones y acciones`. Set `Estado: completo` and
   delete every `_(pendiente…)_`. Never invent names, numbers, links or timestamps: use
   only the transcript, description and frames.

4. **Finalize and validate**:

   ```bash
   .venv/Scripts/python.exe context.py <id> --mode pack --to en fr
   ```

   It rebuilds `report.md`/`meta.json`, translates (optional, free, no key), refreshes
   the dashboard data, validates the folder and prints the reviewed context pack
   (also saved as `extracts/<id>/context.md`). Exit code `0` = ready, `2` = fix errors
   listed under “Revisión”, `1` = bad input. Use `--lang fr` to pack a translation and
   `--json` for machine-readable output.

5. **Answer the user** in their language: short summary, cleaned transcript or key
   points with timestamps, everything on screen and extracted data, analysis (structure,
   techniques, strengths/weaknesses, actions). For several links, compare them and save
   the comparison to `extracts/ESTUDIO.md`.

## Other commands

- `context.py --list` — review state of every video.
- `translate.py --to en fr` — translate study, transcript and captions (`--force`, `--list`).
- `extract.py "<url>"` — raw extractor (`--cookies-from-browser chrome` if login is needed).
- `dashboard/build.py`, `dashboard/serve.py --port 8000` — rebuild / serve the dashboard
  at http://127.0.0.1:8000/. `serve.py` also hosts the local API: `/nuevo` (queue a job
  with `POST /api/analyze`, progress over SSE at `/api/jobs/<id>/events`, copyable prompt
  for the agent), `/buscar` (`GET /api/search?q=`), `/api/health` and `/api/state`. It
  never launches the Freebuff CLI: the human pastes the prompt or writes `analysis.md`.
- `python -m unittest discover -s tests -v` — unit tests (stdlib unittest; CI workflow
  `.github/workflows/ci.yml`).
- `cd dashboard && bun run typecheck && bun run build` — after frontend changes.

## Notes

- Whisper model: `SHORTEXTRACT_MODEL=tiny|base|small|medium|large-v3` (default `base`).
- If Whisper fails or the video has no voice, continue with captions/frames and say so.
- Review errors block “ready”; warnings (silent video, stale report/translation, no local
  video in a clone, missing views) are reported to the user but do not block.
- User notes, checklist and watched flags of the dashboard are physical files:
  `extracts/<id>/notes.md` (per video) and `dashboard/data/state.json` (global). The
  context pack includes the notes of each video when they exist.
