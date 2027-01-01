#!/usr/bin/env python
"""Agent interface for shortextract: ingest, review and return a context pack.

One command turns a URL or an existing folder into a structured, reviewed
package ready to paste into an agent conversation (Markdown or JSON).

Workflow for an agent:
  1. sources :  context.py <url|id> --mode sources
     -> extracts (if URL given), returns metadata, transcript with timestamps,
        captions, frame/contact-sheet paths and the rules to write analysis.md.
  2. The agent reads the contact sheets and writes extracts/<id>/analysis.md.
  3. pack :     context.py <id> --mode pack [--to en fr] [--lang fr]
     -> rebuilds report.md and meta.json, updates the dashboard data, validates
        the folder and prints the reviewed context pack (and saves context.md).

Other uses:
  context.py --list                       list every video with its review state
  context.py <id> --mode pack --json      machine-readable context pack
  context.py <id> --mode pack --lang fr   use the French translation
"""
import argparse
import contextlib
import json
import re
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXTRACTS = ROOT / "extracts"
DASHBOARD_BUILD = ROOT / "dashboard" / "build.py"

REQUIRED_SECTIONS = [
    "resumen",
    "transcripcion limpia",
    "que se ve en pantalla",
    "datos y recursos extraidos",
    "estructura y tecnicas",
    "puntos fuertes y debiles",
    "conclusiones y acciones",
]

STUDY_RULES = """\
- `Resumen`: 2-4 frases: qué es el video, qué afirma y cómo termina.
- `Transcripción limpia`: corrige errores de Whisper con el texto en pantalla y la descripción (nombres, marcas, cifras). Di qué errores corregiste. Si no hay voz, dilo y cita el texto en pantalla o la descripción. Usa citas en bloque para las frases.
- `Qué se ve en pantalla`: escena por escena con marcas de tiempo (`- 00:00-00:04 ...`). Copia cada texto, logo, código, número y etiqueta visible.
- `Datos y recursos extraídos`: listas, enlaces, herramientas, repos, números, afirmaciones, pasos, hashtags, códigos promo.
- `Estructura y técnicas`: gancho, ritmo, recursos visuales, CTA.
- `Puntos fuertes y débiles`: hechos verificables frente a propaganda; contradicciones entre videos.
- `Conclusiones y acciones`: ideas útiles y qué verificar.
- No inventes contenido que no esté en el audio ni en los fotogramas.
- Cambia `Estado: pendiente` por `Estado: completo` y borra todos los `_(pendiente...)_`."""


# ---------- helpers ----------

def _norm(text: str) -> str:
    text = unicodedata.normalize("NFD", text or "")
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", text).strip().lower()


def _fix_encoding() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _hms(sec: float) -> str:
    sec = max(0.0, float(sec or 0))
    m, s = divmod(int(sec), 60)
    return f"{m}:{s:02d}"


def _parse_md(md: str) -> tuple[str | None, dict[str, str]]:
    """Return (title, {normalized section title: body markdown})."""
    title = None
    sections: dict[str, str] = {}
    cur = None
    buf: list[str] = []
    for line in md.replace("\r\n", "\n").split("\n"):
        if line.startswith("# ") and title is None and cur is None:
            title = line[2:].strip()
            continue
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if cur is not None:
                sections[cur] = "\n".join(buf).strip()
            cur = _norm(m.group(1))
            buf = []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        sections[cur] = "\n".join(buf).strip()
    return title, sections


def _check_analysis(text: str, label: str, translated: bool = False) -> list[tuple[str, str, str]]:
    """Return (level, id, message) checks for one analysis markdown file.

    Original studies must use the seven Spanish section names. Translations are
    checked by structure (seven non-empty sections, same as the original), since
    the section names are translated too.
    """
    out: list[tuple[str, str, str]] = []
    title, sections = _parse_md(text)
    if not title:
        out.append(("error", "title", f"{label}: falta el título H1"))
    if translated:
        if len(sections) < len(REQUIRED_SECTIONS):
            out.append(("error", "sections", f"{label}: tiene {len(sections)} secciones y se esperan {len(REQUIRED_SECTIONS)}"))
        empty = [name for name, body in sections.items() if len(re.sub(r"[\s*_`>#-]", "", body)) < 20]
        if empty:
            out.append(("error", "sections-empty", f"{label}: secciones vacías o muy cortas: {', '.join(empty)}"))
        low = text.lower()
        if "(pendiente" in low or "_(pend" in low:
            out.append(("error", "pending", f"{label}: tiene marcadores pendientes; vuelve a traducir con --force"))
        return out
    missing = [s for s in REQUIRED_SECTIONS if s not in sections]
    if missing:
        out.append(("error", "sections", f"{label}: faltan secciones: {', '.join(missing)}"))
    empty = [s for s in REQUIRED_SECTIONS if s in sections and len(re.sub(r"[\s*_`>#-]", "", sections[s])) < 20]
    if empty:
        out.append(("error", "sections-empty", f"{label}: secciones vacías o muy cortas: {', '.join(empty)}"))
    low = text.lower()
    if "(pendiente" in low or "estado: pendiente" in low:
        out.append(("error", "pending", f"{label}: tiene marcadores pendientes; termina el análisis y pon Estado: completo"))
    elif "estado: completo" not in low:
        out.append(("warn", "status", f"{label}: no dice 'Estado: completo' en la cabecera"))
    return out


def _parse_srt_cues(path: Path) -> list[dict]:
    raw = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    cues = []
    ts = re.compile(r"(\d{2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,.]\d{3})")
    for block in re.split(r"\n\s*\n", raw):
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        for i, line in enumerate(lines):
            m = ts.search(line)
            if m:
                text = " ".join(lines[i + 1:]).strip()
                if text:
                    cues.append({"start": m.group(1), "end": m.group(2), "text": text})
                break
    return cues


def _load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return None


# ---------- review ----------

def review_folder(vd: Path) -> dict:
    """Validate one extracts/<id>/ folder. Returns errors, warnings and checks."""
    checks: list[tuple[str, str, str]] = []  # (level, id, message)

    if not vd.is_dir():
        return {"status": "needs-work", "ok": False, "errors": [f"No existe la carpeta {vd}"], "warnings": [], "checks": []}
    meta = _load_json(vd / "meta.json")
    if not isinstance(meta, dict):
        checks.append(("error", "meta", "meta.json no existe o no es JSON válido"))
        meta = {}
    else:
        for key in ("id", "platform", "title"):
            if not meta.get(key):
                checks.append(("warn", "meta-" + key, f"meta.json: falta '{key}'"))
        if not meta.get("url"):
            checks.append(("warn", "meta-url", "meta.json: falta la URL original"))
        if not (meta.get("stats") or {}).get("views"):
            checks.append(("warn", "meta-stats", "meta.json: sin cifras de visitas"))
        if not meta.get("duration_s"):
            checks.append(("warn", "meta-duration", "meta.json: sin duración"))

    # analysis.md (the curated study)
    ap = vd / "analysis.md"
    if not ap.exists() or not ap.read_text(encoding="utf-8", errors="replace").strip():
        checks.append(("error", "analysis", "falta analysis.md"))
    else:
        checks.extend(_check_analysis(ap.read_text(encoding="utf-8", errors="replace"), "analysis.md"))

    # report.md
    rp = vd / "report.md"
    if not rp.exists():
        checks.append(("error", "report", "falta report.md (ejecuta extract.py --rebuild <id>)"))
    elif ap.exists() and rp.stat().st_mtime < ap.stat().st_mtime - 1:
        checks.append(("warn", "report-stale", "report.md es más viejo que analysis.md; ejecuta extract.py --rebuild <id>"))

    # media and frames
    if not list((vd / "frames").glob("f_*.jpg")) if (vd / "frames").exists() else True:
        checks.append(("error", "frames", "no hay fotogramas (frames/f_*.jpg)"))
    if not list((vd / "frames").glob("contact_*.jpg")) if (vd / "frames").exists() else True:
        checks.append(("warn", "sheets", "no hay hojas de contacto (frames/contact_*.jpg)"))
    video = list((vd / "media").glob("video.*")) if (vd / "media").exists() else []
    if not video:
        checks.append(("warn", "media", "media/video.mp4 no está descargado (el paquete de contexto sigue sirviendo)"))

    # transcript / captions
    tj = vd / "transcript" / "transcript.json"
    transcript = _load_json(tj) if tj.exists() else None
    segs = (transcript or {}).get("segments") if isinstance(transcript, dict) else None
    if not isinstance(segs, list):
        segs = None
    caps = sorted((vd / "captions").glob("video*.srt")) if (vd / "captions").exists() else []
    if not caps and segs is None:
        checks.append(("warn", "sources", "sin transcripción ni subtítulos (video mudo o fallo de Whisper): el estudio se basa en los fotogramas"))
    elif segs is None:
        checks.append(("warn", "transcript", "sin transcripción de Whisper (se usarán los subtítulos)"))
    elif len(segs) == 0:
        checks.append(("warn", "transcript-empty", "la transcripción de Whisper está vacía (video sin voz)"))

    # translations
    tdir = vd / "translations"
    if tdir.exists():
        for ld in sorted(p for p in tdir.iterdir() if p.is_dir()):
            ta = ld / "analysis.md"
            if ta.exists():
                checks.extend(_check_analysis(ta.read_text(encoding="utf-8", errors="replace"), f"translations/{ld.name}/analysis.md", translated=True))
                if ap.exists() and ta.stat().st_mtime < ap.stat().st_mtime - 1 and "pending" not in ta.read_text(encoding="utf-8", errors="replace").lower():
                    checks.append(("warn", "translation-stale", f"translations/{ld.name}/analysis.md es más viejo que analysis.md; ejecuta translate.py --to {ld.name} --force"))
            tt = ld / "transcript.json"
            if tt.exists():
                td = _load_json(tt)
                if not isinstance(td, dict) or not isinstance(td.get("segments"), list):
                    checks.append(("error", "translation-transcript", f"translations/{ld.name}/transcript.json no es válido"))
            tc = ld / "captions.srt"
            if tc.exists() and not _parse_srt_cues(tc):
                checks.append(("warn", "translation-captions", f"translations/{ld.name}/captions.srt está vacío o mal formado"))

    errors = [m for lvl, _, m in checks if lvl == "error"]
    warnings = [m for lvl, _, m in checks if lvl == "warn"]
    return {
        "status": "ready" if not errors else "needs-work",
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "checks": [{"level": lvl, "id": cid, "message": msg} for lvl, cid, msg in checks],
    }


# ---------- content loading ----------

def _find_caption(vd: Path) -> tuple[str | None, Path | None]:
    cdir = vd / "captions"
    if not cdir.exists():
        return None, None
    srts = sorted(cdir.glob("video*.srt"))
    if not srts:
        return None, None
    chosen = srts[0]
    tag = chosen.stem.split(".", 1)[1] if "." in chosen.stem else ""
    return tag or None, chosen


def _study_for(vd: Path, lang: str | None) -> dict:
    """Study markdown for the requested language (None = original analysis.md)."""
    if lang:
        ta = vd / "translations" / lang / "analysis.md"
        if ta.exists():
            md = ta.read_text(encoding="utf-8", errors="replace")
            title, sections = _parse_md(md)
            return {"language": lang, "translated": True, "title": title, "sections": list(sections), "markdown": md.strip()}
    ap = vd / "analysis.md"
    md = ap.read_text(encoding="utf-8", errors="replace") if ap.exists() else ""
    title, sections = _parse_md(md)
    return {"language": "es", "translated": False, "title": title, "sections": list(sections), "markdown": md.strip()}


def _transcript_for(vd: Path, lang: str | None) -> dict | None:
    if lang:
        tt = vd / "translations" / lang / "transcript.json"
        td = _load_json(tt) if tt.exists() else None
        if isinstance(td, dict) and isinstance(td.get("segments"), list):
            return {"language": lang, "translated": True, "segments": td["segments"]}
    td = _load_json(vd / "transcript" / "transcript.json")
    if isinstance(td, dict) and isinstance(td.get("segments"), list):
        return {"language": td.get("language"), "translated": False, "segments": td["segments"]}
    return None


def _captions_for(vd: Path, lang: str | None) -> dict | None:
    if lang:
        tc = vd / "translations" / lang / "captions.srt"
        if tc.exists():
            cues = _parse_srt_cues(tc)
            if cues:
                return {"language": lang, "translated": True, "tag": lang, "cues": cues}
    tag, path = _find_caption(vd)
    if path:
        cues = _parse_srt_cues(path)
        if cues:
            return {"language": tag, "translated": False, "tag": tag, "cues": cues}
    return None


def _translations_index(vd: Path) -> dict:
    out = {}
    tdir = vd / "translations"
    if not tdir.exists():
        return out
    for ld in sorted(p for p in tdir.iterdir() if p.is_dir()):
        entry = {}
        if (ld / "analysis.md").exists():
            entry["study"] = True
        td = _load_json(ld / "transcript.json") if (ld / "transcript.json").exists() else None
        if isinstance(td, dict) and isinstance(td.get("segments"), list):
            entry["transcript"] = True
        if (ld / "captions.srt").exists() and _parse_srt_cues(ld / "captions.srt"):
            entry["captions"] = True
        if entry:
            out[ld.name] = entry
    return out


def _frames_info(vd: Path) -> dict:
    fdir = vd / "frames"
    frames = sorted(p.name for p in fdir.glob("f_*.jpg")) if fdir.exists() else []
    sheets = sorted(p.name for p in fdir.glob("contact_*.jpg")) if fdir.exists() else []
    return {
        "count": len(frames),
        "sheets": [f"frames/{s}" for s in sheets],
        "sheet_paths_abs": [str((fdir / s).resolve()) for s in sheets],
        "thumbnails": [f"frames/{f}" for f in frames[:4]],
    }


def build_pack(vd: Path, review: dict, lang: str | None) -> dict:
    meta = _load_json(vd / "meta.json") or {}
    study = _study_for(vd, lang)
    transcript = _transcript_for(vd, lang)
    captions = _captions_for(vd, lang)
    frames = _frames_info(vd)
    translations = _translations_index(vd)
    available = sorted(translations)
    np = vd / "notes.md"
    user_notes = np.read_text(encoding="utf-8", errors="replace").strip() if np.exists() else ""
    return {
        "schema": "shortextract.context/1",
        "generated": date.today().isoformat(),
        "id": vd.name,
        "review": review,
        "meta": meta,
        "platform": meta.get("platform"),
        "title": study.get("title") or meta.get("title") or vd.name,
        "url": meta.get("url"),
        "uploader": meta.get("uploader"),
        "upload_date": meta.get("upload_date"),
        "duration_s": meta.get("duration_s"),
        "duration_label": _hms(meta.get("duration_s") or 0),
        "stats": meta.get("stats") or {},
        "content_language": lang or "es",
        "available_languages": available,
        "translations": translations,
        "study": study,
        "transcript": transcript,
        "captions": captions,
        "user_notes": user_notes,
        "frames": frames,
        "files": {
            "folder": str(vd),
            "analysis": str((vd / "analysis.md").resolve()),
            "report": str((vd / "report.md").resolve()),
            "meta": str((vd / "meta.json").resolve()),
            "context": str((vd / "context.md").resolve()),
            "raw": str((vd / "raw" / "video.info.json").resolve()),
        },
    }


def pack_to_markdown(p: dict) -> str:
    meta = p["meta"]
    r = p["review"]
    out: list[str] = []
    out.append(f"# shortextract · {p['title']}")
    out.append("")
    out.append(f"- **Id:** `{p['id']}`")
    out.append(f"- **Plataforma:** {p.get('platform') or '?'} · **Autor:** {p.get('uploader') or '?'} · **Fecha:** {p.get('upload_date') or '?'}")
    out.append(f"- **Duración:** {p['duration_label']} ({p.get('duration_s') or '?'} s)")
    out.append(f"- **URL:** {p.get('url') or '?'}")
    stats = p.get("stats") or {}
    if any(stats.values()):
        out.append(f"- **Datos:** {stats.get('views')} visitas · {stats.get('likes')} me gusta · {stats.get('comments')} comentarios")
    study = p["study"]
    langs = p.get("available_languages") or []
    out.append(
        f"- **Contenido:** estudio en {study['language']} ({'traducción' if study['translated'] else 'original'})"
        + (f" · traducciones: {', '.join(langs)}" if langs else "")
    )
    out.append(f"- **Estado de revisión:** {'lista ✅' if r['ok'] else 'con errores ❌'}")
    out.append("")
    out.append("## Revisión")
    out.append("")
    if not r["errors"] and not r["warnings"]:
        out.append("Sin errores ni avisos: la carpeta está completa y revisada.")
    else:
        for e in r["errors"]:
            out.append(f"- ❌ {e}")
        for w in r["warnings"]:
            out.append(f"- ⚠️ {w}")
    out.append("")
    if p.get("user_notes"):
        out.append("## Notas y revisión del usuario")
        out.append("")
        out.append(p["user_notes"])
        out.append("")
    out.append("## Estudio")
    out.append("")
    out.append(study["markdown"] or "_(sin análisis todavía)_")
    out.append("")
    tr = p.get("transcript")
    if tr and tr.get("segments"):
        out.append(f"## Transcripción con marcas de tiempo ({tr.get('language') or '?'}{', traducción' if tr.get('translated') else ''})")
        out.append("")
        for s in tr["segments"]:
            text = str(s.get("text") or "").strip()
            if text:
                start = s.get("start") or 0
                start = float(start) if not isinstance(start, str) else 0.0
                out.append(f"- `[{_hms(start)}]` {text}")
        out.append("")
    cp = p.get("captions")
    if cp and cp.get("cues") and (not tr or not tr.get("segments")):
        out.append(f"## Subtítulos ({cp.get('tag') or '?'}{', traducción' if cp.get('translated') else ''})")
        out.append("")
        for c in cp["cues"]:
            out.append(f"- `{c['start']}` {c['text']}")
        out.append("")
    fr = p.get("frames") or {}
    out.append("## Fotogramas")
    out.append("")
    out.append(f"- {fr.get('count', 0)} fotogramas; hojas de contacto: {', '.join(fr.get('sheets') or []) or '(ninguna)'}")
    for sp in fr.get("sheet_paths_abs") or []:
        out.append(f"- Hoja de contacto: `{sp}`")
    for th in fr.get("thumbnails") or []:
        out.append(f"- Miniatura: `extracts/{p['id']}/{th}`")
    out.append("")
    out.append("## Archivos")
    out.append("")
    for k in ("analysis", "report", "meta", "context", "raw"):
        out.append(f"- {k}: `{p['files'][k]}`")
    out.append("")
    return "\n".join(out)


def sources_to_markdown(vd: Path, review: dict, lang: str | None) -> str:
    meta = _load_json(vd / "meta.json") or {}
    title = meta.get("title") or vd.name
    transcript = _transcript_for(vd, lang)
    captions = _captions_for(vd, lang)
    frames = _frames_info(vd)
    stats = meta.get("stats") or {}
    out: list[str] = []
    out.append(f"# shortextract · fuentes para estudiar `{vd.name}`")
    out.append("")
    out.append(f"- **Título:** {title}")
    out.append(f"- **Plataforma:** {meta.get('platform') or '?'} · **Autor:** {meta.get('uploader') or '?'} · **Fecha:** {meta.get('upload_date') or '?'}")
    out.append(f"- **Duración:** {_hms(meta.get('duration_s') or 0)} ({meta.get('duration_s') or '?'} s) · **URL:** {meta.get('url') or '?'}")
    if any(stats.values()):
        out.append(f"- **Datos:** {stats.get('views')} visitas · {stats.get('likes')} me gusta · {stats.get('comments')} comentarios")
    if meta.get("description"):
        out.append(f"- **Descripción:** {meta.get('description')}")
    out.append(f"- **Idioma detectado (Whisper):** {meta.get('language') or '?'} · **Subtítulos de plataforma:** {', '.join(p.name for p in sorted((vd / 'captions').glob('video*.srt'))) if (vd / 'captions').exists() else 'ninguno'}")
    out.append("")
    out.append("## Cómo terminar el estudio")
    out.append("")
    out.append("1. Lee TODAS las hojas de contacto (rutas absolutas abajo) y, si hace falta, los fotogramas individuales.")
    out.append(f"2. Escribe `{str((vd / 'analysis.md').resolve())}` con este esqueleto y estas reglas:")
    out.append("")
    out.append("```markdown")
    out.append(f"# {title}")
    out.append("")
    out.append(f"- Video: `{vd.name}` ({meta.get('platform') or '?'})")
    out.append(f"- Autor: {meta.get('uploader') or '?'}")
    out.append(f"- Duración: {_hms(meta.get('duration_s') or 0)} ({meta.get('duration_s') or '?'} s)")
    out.append(f"- Idioma detectado: {meta.get('language') or '?'}")
    out.append("- Estado: completo")
    out.append("")
    for name in ("Resumen", "Transcripción limpia", "Qué se ve en pantalla", "Datos y recursos extraídos", "Estructura y técnicas", "Puntos fuertes y débiles", "Conclusiones y acciones"):
        out.append(f"## {name}")
        out.append("")
    out.append("```")
    out.append("")
    out.append(STUDY_RULES)
    out.append("")
    out.append(f"3. Ejecuta `context.py {vd.name} --mode pack` (añade `--to en fr` si quieres traducciones). Ese comando regenera el reporte, actualiza el dashboard, revisa la carpeta y devuelve el paquete final.")
    out.append("")
    out.append("## Hojas de contacto (léelas en este orden)")
    out.append("")
    for sp in frames.get("sheet_paths_abs") or []:
        out.append(f"- `{sp}`")
    if not frames.get("sheet_paths_abs"):
        out.append("- (no hay hojas de contacto; revisa `frames/`)")
    out.append("")
    if transcript and transcript.get("segments") is not None:
        out.append(f"## Transcripción con marcas de tiempo ({transcript.get('language') or '?'})")
        out.append("")
        if transcript["segments"]:
            for s in transcript["segments"]:
                text = str(s.get("text") or "").strip()
                if text:
                    start = s.get("start") or 0
                    start = float(start) if not isinstance(start, str) else 0.0
                    out.append(f"- `[{_hms(start)}]` {text}")
        else:
            out.append("_(Whisper no devolvió texto: el video no tiene voz o no se pudo transcribir.)_")
        out.append("")
    else:
        out.append("## Transcripción")
        out.append("")
        out.append("_(sin transcripción de Whisper)_")
        out.append("")
    if captions and captions.get("cues"):
        out.append(f"## Subtítulos ({captions.get('tag') or '?'})")
        out.append("")
        for c in captions["cues"]:
            out.append(f"- `{c['start']}` {c['text']}")
        out.append("")
    if not review["ok"]:
        out.append("## Avisos actuales")
        out.append("")
        for e in review["errors"]:
            out.append(f"- ❌ {e}")
        for w in review["warnings"]:
            out.append(f"- ⚠️ {w}")
        out.append("")
    out.append("## Archivos de la carpeta")
    out.append("")
    out.append(f"- Carpeta: `{vd.resolve()}`")
    out.append(f"- Video local: `{(vd / 'media').resolve()}`")
    out.append(f"- Reporte técnico: `{str((vd / 'report.md').resolve())}`")
    out.append(f"- Metadatos: `{str((vd / 'meta.json').resolve())}`")
    out.append("")
    return "\n".join(out)


# ---------- pipeline calls ----------

def ingest(token: str, out_root: Path, cookies: str | None) -> Path:
    import extract

    with contextlib.redirect_stdout(sys.stderr):
        outdir = extract.process(token, out_root, cookies)
    return outdir


def rebuild(vd: Path) -> None:
    import extract

    with contextlib.redirect_stdout(sys.stderr):
        extract.rebuild(vd)


def translate_folder(vd: Path, targets: list[str], study_from: str, provider: str, force: bool) -> None:
    import translate

    with contextlib.redirect_stdout(sys.stderr):
        translate.translate_video(vd, targets, study_from, provider, force, True, True)


def build_dashboard() -> bool:
    proc = subprocess.run([sys.executable, str(DASHBOARD_BUILD)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if proc.returncode != 0:
        print(proc.stdout[-800:], file=sys.stderr)
        return False
    return True


def resolve(token: str, out_root: Path, cookies: str | None) -> Path:
    if token.startswith(("http://", "https://")):
        return ingest(token, out_root, cookies)
    for cand in (out_root / token, Path(token)):
        if cand.is_dir():
            return cand
    raise FileNotFoundError(f"no existe el video ni la carpeta: {token}")


def list_videos(out_root: Path) -> str:
    lines = ["# shortextract · videos", "", "| Id | Título | Estado | Errores | Avisos | Traducciones |", "|---|---|---|---|---|---|"]
    for vd in sorted(p for p in out_root.iterdir() if p.is_dir() and (p / "meta.json").exists()):
        r = review_folder(vd)
        meta = _load_json(vd / "meta.json") or {}
        langs = ", ".join(sorted(_translations_index(vd))) or "—"
        ap = vd / "analysis.md"
        title = _parse_md(ap.read_text(encoding="utf-8", errors="replace"))[0] if ap.exists() else None
        title = (title or meta.get("title") or vd.name).replace("|", "/").replace("\n", " ")
        if len(title) > 70:
            title = title[:67].rstrip() + "..."
        lines.append(f"| `{vd.name}` | {title} | {'lista' if r['ok'] else 'revisar'} | {len(r['errors'])} | {len(r['warnings'])} | {langs} |")
    return "\n".join(lines)


# ---------- main ----------

def main() -> None:
    _fix_encoding()
    ap = argparse.ArgumentParser(
        description="shortextract agent interface: extract, review and return a context pack ready for a conversation.",
    )
    ap.add_argument("inputs", nargs="*", help="video URL(s) and/or extracts/<id> folder name(s)")
    ap.add_argument("--mode", choices=["pack", "sources"], default="pack", help="pack (default): final reviewed context; sources: material to write the study")
    ap.add_argument("--out-dir", default=str(EXTRACTS))
    ap.add_argument("--to", nargs="+", default=[], metavar="LANG", help="translate to these languages before packing (e.g. --to en fr)")
    ap.add_argument("--lang", default=None, metavar="LANG", help="content language of the pack (default: original)")
    ap.add_argument("--study-from", default="es", metavar="LANG", help="language of analysis.md (default: es)")
    ap.add_argument("--provider", choices=["google", "mymemory"], default="google")
    ap.add_argument("--force-translate", action="store_true")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--json", dest="format", action="store_const", const="json", help="alias of --format json")
    ap.add_argument("--out", default=None, help="write the output to this file instead of stdout")
    ap.add_argument("--cookies-from-browser", default=None)
    ap.add_argument("--no-build", action="store_true", help="do not refresh dashboard/public/data.json")
    ap.add_argument("--list", action="store_true", help="list every video with its review state")
    args = ap.parse_args()

    out_root = Path(args.out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    if args.list:
        text = list_videos(out_root)
        print(text)
        return
    if not args.inputs:
        ap.error("indica una URL o un id/carpeta (o usa --list)")

    targets: list[str] = []
    for chunk in args.to:
        for code in chunk.replace(",", " ").split():
            code = code.lower()
            if code not in targets:
                targets.append(code)

    folders: list[Path] = []
    failed = False
    for token in args.inputs:
        try:
            vd = resolve(token, out_root, args.cookies_from_browser)
            folders.append(vd)
            if targets:
                translate_folder(vd, targets, args.study_from, args.provider, args.force_translate)
            if args.mode == "pack":
                rebuild(vd)
        except Exception as e:
            failed = True
            print(f"[FAIL] {token}: {e}", file=sys.stderr)

    if not folders:
        sys.exit(1)

    if args.mode == "pack" and not args.no_build:
        if not build_dashboard():
            print("[warn] no se pudo actualizar dashboard/public/data.json", file=sys.stderr)

    blocks: list[str] = []
    json_items: list[dict] = []
    all_ok = True
    for vd in folders:
        review = review_folder(vd)
        all_ok = all_ok and review["ok"]
        if args.mode == "sources":
            blocks.append(sources_to_markdown(vd, review, args.lang))
        else:
            pack = build_pack(vd, review, args.lang)
            md = pack_to_markdown(pack)
            (vd / "context.md").write_text(md, encoding="utf-8")
            blocks.append(md)
            json_items.append(pack)

    if args.format == "json":
        payload = json_items[0] if len(json_items) == 1 else {"schema": "shortextract.context/1", "generated": date.today().isoformat(), "packages": json_items}
        text = json.dumps(payload, ensure_ascii=False, indent=1)
    else:
        text = "\n\n---\n\n".join(blocks)

    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"escrito en {args.out} ({len(text)} caracteres)", file=sys.stderr)
    else:
        print(text)

    sys.exit(0 if (all_ok and not failed) else 2)


if __name__ == "__main__":
    main()
