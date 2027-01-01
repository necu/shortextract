#!/usr/bin/env python
"""Build the dashboard dataset (dashboard/public/data.json) and extracts/INDEX.md
from the standardized folders extracts/<id>/.

Usage: .venv/Scripts/python.exe dashboard/build.py
"""
import html
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXTRACTS = ROOT / "extracts"
OUT_FILE = Path(__file__).resolve().parent / "public" / "data.json"


# ---------- tiny markdown -> html ----------

def md_inline(text):
    t = html.escape(text)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"(?<![\w_])_([^_\n]+)_(?![\w_])", r"<em>\1</em>", t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', t)
    return t


def md_to_html(md):
    lines = md.replace("\r\n", "\n").split("\n")
    out, i, n = [], 0, len(lines)
    block_start = re.compile(r"^(#{1,4}\s|```|\||>|[-*]\s|\d+\.\s|[-*_]{3,}$)")
    while i < n:
        s = lines[i].strip()
        if not s:
            i += 1
            continue
        if s.startswith("```"):
            i += 1
            code = []
            while i < n and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>" + html.escape("\n".join(code)) + "</code></pre>")
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", s)
        if m:
            lvl = min(len(m.group(1)) + 1, 5)
            out.append(f"<h{lvl}>{md_inline(m.group(2))}</h{lvl}>")
            i += 1
            continue
        if re.match(r"^[-*_]{3,}$", s):
            out.append("<hr>")
            i += 1
            continue
        if s.startswith("|") and i + 1 < n and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1].strip()):
            def cells(row):
                row = row.strip()
                if row.startswith("|"):
                    row = row[1:]
                if row.endswith("|"):
                    row = row[:-1]
                return [c.strip() for c in row.split("|")]

            head = cells(lines[i])
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            parts = ['<div class="table-wrap"><table><thead><tr>']
            parts += [f"<th>{md_inline(c)}</th>" for c in head]
            parts.append("</tr></thead><tbody>")
            for r in rows:
                parts.append("<tr>" + "".join(f"<td>{md_inline(c)}</td>" for c in r) + "</tr>")
            parts.append("</tbody></table></div>")
            out.append("".join(parts))
            continue
        if s.startswith(">"):
            block = []
            while i < n and lines[i].strip().startswith(">"):
                block.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append("<blockquote>" + "<br>".join(md_inline(x) for x in block if x) + "</blockquote>")
            continue
        if re.match(r"^[-*]\s+", s):
            items = []
            while i < n and re.match(r"^\s*[-*]\s+", lines[i]):
                items.append(re.sub(r"^\s*[-*]\s+", "", lines[i]))
                i += 1
            out.append("<ul>" + "".join(f"<li>{md_inline(x)}</li>" for x in items) + "</ul>")
            continue
        if re.match(r"^\d+\.\s+", s):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+\.\s+", "", lines[i]))
                i += 1
            out.append("<ol>" + "".join(f"<li>{md_inline(x)}</li>" for x in items) + "</ol>")
            continue
        para = []
        while i < n and lines[i].strip() and not block_start.match(lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        if para:
            out.append("<p>" + md_inline(" ".join(para)) + "</p>")
        else:
            i += 1
    return "\n".join(out)


def split_sections(md):
    title = None
    sections = []
    cur = None
    for line in md.replace("\r\n", "\n").split("\n"):
        if line.startswith("# ") and title is None and cur is None:
            title = line[2:].strip()
            continue
        if line.startswith("## "):
            cur = {"title": line[3:].strip(), "raw": []}
            sections.append(cur)
        elif cur is not None:
            cur["raw"].append(line)
    out = []
    for s in sections:
        raw = "\n".join(s["raw"]).strip()
        out.append({"title": s["title"], "raw": raw, "html": md_to_html(raw)})
    return title, out


def plain_md(text):
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    t = re.sub(r"[*_`>#]+", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def parse_srt(path):
    raw = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    cues = []
    ts = re.compile(r"(\d{2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,.]\d{3})")
    for block in re.split(r"\n\s*\n", raw):
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        for i, line in enumerate(lines):
            m = ts.search(line)
            if m:
                text = " ".join(lines[i + 1 :]).strip()
                text = re.sub(r"<[^>]+>", "", text)
                if text:
                    cues.append({"start": m.group(1), "end": m.group(2), "text": text})
                break
    return cues


def duration_label(sec):
    sec = int(round(sec or 0))
    return f"{sec // 60}:{sec % 60:02d}"


def load_video(vd):
    meta = json.loads((vd / "meta.json").read_text(encoding="utf-8"))
    vid = vd.name
    base = f"/extracts/{vid}"

    analysis_path = vd / "analysis.md"
    analysis_md = analysis_path.read_text(encoding="utf-8", errors="replace") if analysis_path.exists() else ""
    analysis_title, sections = split_sections(analysis_md)
    title = (analysis_title or meta.get("title") or vid).strip()
    resumen = next((s["raw"] for s in sections if s["title"].lower().startswith("resumen")), "")
    summary = plain_md(resumen)
    if not summary or summary.startswith("(pendiente"):
        summary = "Análisis pendiente."

    transcript = []
    tjson = vd / "transcript" / "transcript.json"
    if tjson.exists():
        try:
            transcript = json.loads(tjson.read_text(encoding="utf-8")).get("segments", [])
        except Exception:
            transcript = []

    cap = {"tag": None, "cues": []}
    cdir = vd / "captions"
    if cdir.exists():
        srts = sorted(cdir.glob("video*.srt"))
        if srts:
            chosen = srts[0]
            cap = {
                "tag": chosen.stem.split(".", 1)[1] if "." in chosen.stem else chosen.stem,
                "cues": parse_srt(chosen),
            }

    translations = load_translations(vd, summary)

    fdir = vd / "frames"
    frames = [f"{base}/frames/{p.name}" for p in sorted(fdir.glob("f_*.jpg"))] if fdir.exists() else []
    sheets = [f"{base}/frames/{p.name}" for p in sorted(fdir.glob("contact_*.jpg"))] if fdir.exists() else []
    thumbnail = frames[0] if frames else (sheets[0] if sheets else "")
    video_file = vd / "media" / "video.mp4"

    platform = meta.get("platform") or "?"
    return {
        "id": vid,
        "platform": platform,
        "platform_slug": re.sub(r"[^a-z0-9]+", "-", platform.lower()).strip("-"),
        "url": meta.get("url") or "",
        "title": title,
        "uploader": meta.get("uploader") or "?",
        "description": meta.get("description") or "",
        "duration_s": meta.get("duration_s") or 0,
        "duration_label": duration_label(meta.get("duration_s") or 0),
        "upload_date": meta.get("upload_date") or "",
        "stats": {
            "views": (meta.get("stats") or {}).get("views"),
            "likes": (meta.get("stats") or {}).get("likes"),
            "comments": (meta.get("stats") or {}).get("comments"),
        },
        "language": meta.get("language"),
        "status": (meta.get("analysis") or {}).get("status") or "pending",
        "thumbnail": thumbnail,
        "video": f"{base}/media/video.mp4" if video_file.exists() else "",
        "report": f"{base}/report.md",
        "analysis": f"{base}/analysis.md",
        "raw": f"{base}/raw/video.info.json",
        "sheets": sheets,
        "frames": frames,
        "frame_interval": (meta.get("frames") or {}).get("interval_s") or 0,
        "summary": summary,
        "sections": sections,
        "transcript": transcript,
        "captions": cap,
        "translations": translations,
        "context": f"{base}/context.md" if (vd / "context.md").exists() else "",
        "notes": f"{base}/notes.md" if (vd / "notes.md").exists() else "",
        "files": meta.get("files") or [],
    }


def load_translations(vd, fallback_summary):
    """Read extracts/<id>/translations/<lang>/ written by translate.py."""
    translations = {}
    tdir = vd / "translations"
    if not tdir.exists():
        return translations
    for ld in sorted(tdir.iterdir()):
        if not ld.is_dir():
            continue
        lang = ld.name
        entry = {}
        a = ld / "analysis.md"
        if a.exists():
            tmd = a.read_text(encoding="utf-8", errors="replace")
            ttitle, tsecs = split_sections(tmd)
            if tsecs:
                entry["sections"] = tsecs
                if ttitle:
                    entry["title"] = ttitle
                tres = next((s["raw"] for s in tsecs if s["title"].lower().startswith("resumen")), tsecs[0]["raw"])
                ts = plain_md(tres)
                entry["summary"] = ts if ts and not ts.startswith("(pend") else fallback_summary
        tj = ld / "transcript.json"
        if tj.exists():
            try:
                entry["transcript"] = json.loads(tj.read_text(encoding="utf-8")).get("segments", [])
            except Exception:
                pass
        cs = ld / "captions.srt"
        if cs.exists():
            entry["captions"] = {"tag": lang, "cues": parse_srt(cs)}
        if entry:
            translations[lang] = entry
    return translations


def load_docs():
    docs = []
    estudio = EXTRACTS / "ESTUDIO.md"
    if estudio.exists():
        md = estudio.read_text(encoding="utf-8", errors="replace")
        title, _ = split_sections(md)
        lines = md.splitlines()
        body = "\n".join(lines[1:]) if lines and lines[0].startswith("# ") else md
        docs.append({"slug": "estudio-facebook", "title": title or "Estudio comparativo", "html": md_to_html(body)})
    return docs


def build_index(videos):
    lines = [
        "# Índice de videos analizados",
        "",
        f"Generado por `dashboard/build.py` el {date.today().isoformat()}. Cada carpeta `extracts/<id>/` sigue la misma estructura: "
        "`meta.json`, `report.md`, `analysis.md`, `media/`, `transcript/`, `captions/`, `frames/`, `raw/`.",
        "",
        "| Video | Plataforma | Autor | Duración | Fecha | Estado | Archivos |",
        "|---|---|---|---|---|---|---|",
    ]
    for v in videos:
        title = (v["title"] or v["id"]).replace("|", "/")
        date_s = v["upload_date"] or "?"
        if len(date_s) == 8:
            date_s = f"{date_s[:4]}-{date_s[4:6]}-{date_s[6:]}"
        estado = "completo" if v["status"] == "complete" else "pendiente"
        lines.append(
            f"| [{title}]({v['id']}/analysis.md) | {v['platform']} | {v['uploader']} | "
            f"{v['duration_label']} | {date_s} | {estado} | "
            f"[análisis]({v['id']}/analysis.md) · [reporte]({v['id']}/report.md) · [datos]({v['id']}/meta.json) |"
        )
    (EXTRACTS / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    videos = []
    for vd in sorted(EXTRACTS.iterdir()):
        if vd.is_dir() and (vd / "meta.json").exists():
            videos.append(load_video(vd))
    videos.sort(key=lambda v: (v["upload_date"] or "", v["id"]), reverse=True)

    platforms = {}
    for v in videos:
        p = platforms.setdefault(v["platform_slug"], {"slug": v["platform_slug"], "label": v["platform"], "count": 0})
        p["count"] += 1

    payload = {
        "schema": 2,
        "generated": date.today().isoformat(),
        "stats": {
            "videos": len(videos),
            "platforms": len(platforms),
            "duration_s": round(sum(v["duration_s"] or 0 for v in videos), 2),
            "frames": sum(len(v["frames"]) for v in videos),
            "analyzed": sum(1 for v in videos if v["status"] == "complete"),
            "views": sum((v["stats"]["views"] or 0) for v in videos),
        },
        "platforms": sorted(platforms.values(), key=lambda p: (-p["count"], p["label"])),
        "videos": videos,
        "docs": load_docs(),
    }
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    build_index(videos)
    print(f"built dashboard data: {len(videos)} videos, {len(payload['docs'])} docs -> {OUT_FILE}")


if __name__ == "__main__":
    main()
