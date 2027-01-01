#!/usr/bin/env python
"""shortextract: download a reel/short, transcribe the audio, build contact sheets
and write a standardized folder per video.

Layout of extracts/<video_id>/:
  meta.json                 normalized metadata (machine-readable)
  report.md                 generated technical report + embedded analysis
  analysis.md               curated analysis (edited by the agent, kept on re-runs)
  media/video.mp4           downloaded video
  media/audio.wav           16 kHz mono audio
  transcript/transcript.*   Whisper transcript (.txt / .srt / .json)
  captions/video.<lang>.srt platform subtitles
  frames/f_*.jpg            sampled frames
  frames/contact_*.jpg      timestamped contact sheets
  raw/video.info.json       yt-dlp raw info

Usage:
    .venv/Scripts/python.exe extract.py <url> [<url> ...] [--out extracts]
    .venv/Scripts/python.exe extract.py --rebuild <outdir> [<outdir> ...]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
DEFAULT_OUT = ROOT / "extracts"
MODEL_NAME = os.environ.get("SHORTEXTRACT_MODEL", "base")
FRAME_INTERVAL_MIN = 1.5
MAX_FRAMES = 24
GRID = (4, 4)
THUMB_W = 480
SUBDIRS = ("media", "transcript", "captions", "frames", "raw")
PLATFORM_NAMES = {
    "youtube": "YouTube",
    "facebook": "Facebook",
    "instagram": "Instagram",
    "tiktok": "TikTok",
    "twitter": "X",
}


def run(cmd):
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"command failed ({proc.returncode}): {' '.join(map(str, cmd))}\n{proc.stdout[-3000:]}")
    return proc.stdout


def ensure_layout(outdir):
    outdir.mkdir(parents=True, exist_ok=True)
    for sub in SUBDIRS:
        (outdir / sub).mkdir(exist_ok=True)


def platform_name(info):
    key = (info.get("extractor_key") or info.get("extractor") or "").lower()
    for k, v in PLATFORM_NAMES.items():
        if k in key:
            return v
    web = info.get("webpage_url") or ""
    host = re.sub(r"^www\.", "", re.sub(r"^https?://", "", web)).split("/")[0]
    return host or "?"


def download(url, outdir, cookies_from_browser=None):
    import yt_dlp

    media = outdir / "media"
    opts = {
        "outtmpl": {"default": str(media / "video.%(ext)s")},
        "format": "bestvideo+bestaudio/best",
        "merge_output_format": "mp4",
        "writeinfojson": True,
        "quiet": True,
        "noprogress": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 30,
        "restrictfilenames": True,
    }
    if cookies_from_browser:
        opts["cookiesfrombrowser"] = (cookies_from_browser,)
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    for p in media.glob("*.info.json"):
        p.replace(outdir / "raw" / "video.info.json")
    return info


def fetch_captions(url, outdir, info, cookies_from_browser=None):
    """Download platform subtitles/auto-captions in English or Spanish. Never fatal.

    YouTube often answers timedtext requests with HTTP 429, so each language is
    fetched on its own and any failure is ignored (Whisper still transcribes).
    """
    import time
    import yt_dlp

    has_subs = bool(info.get("subtitles")) or bool(info.get("automatic_captions"))
    if not has_subs:
        return
    base = {
        "outtmpl": {"default": str(outdir / "captions" / "video.%(ext)s")},
        "skip_download": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitlesformat": "srt/best",
        "quiet": True,
        "noprogress": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 30,
        "retries": 1,
    }
    if cookies_from_browser:
        base["cookiesfrombrowser"] = (cookies_from_browser,)
    for lang in ("en", "es"):
        for attempt in range(2):
            try:
                with yt_dlp.YoutubeDL(dict(base, subtitleslangs=[lang])) as ydl:
                    ydl.extract_info(url, download=True)
                break
            except Exception as e:
                print(f"  captions '{lang}' attempt {attempt + 1} failed: {str(e)[:120]}", flush=True)
                time.sleep(1 + attempt * 3)
        time.sleep(0.5)


def find_video(outdir):
    for d in (outdir / "media", outdir):
        for ext in ("mp4", "mkv", "webm", "mov"):
            found = sorted(d.glob(f"video*.{ext}"))
            if found:
                return found[0]
    raise FileNotFoundError(f"no video file in {outdir}")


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


def pick_subtitle(outdir, lang=None):
    cdir = outdir / "captions"
    subs = sorted(cdir.glob("video*.srt")) if cdir.exists() else []
    if not subs:
        return None, []
    lang = (lang or "").lower()

    def rank(p):
        tag = p.stem.split(".", 1)[1].lower() if "." in p.stem else ""
        if lang and tag.startswith(lang):
            return 0
        if tag.startswith("es"):
            return 1
        if tag.startswith("en"):
            return 2
        return 3

    subs.sort(key=rank)
    chosen = subs[0]
    tag = chosen.stem.split(".", 1)[1] if "." in chosen.stem else chosen.stem
    return tag, parse_srt(chosen)


def transcribe(video, outdir, language=None):
    wav = outdir / "media" / "audio.wav"
    run(["ffmpeg", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", str(wav)])

    tdir = outdir / "transcript"
    tdir.mkdir(exist_ok=True)
    worker = ROOT / "_transcribe_worker.py"
    cmd = [sys.executable, str(worker), str(wav), str(tdir), language or "auto", MODEL_NAME]
    env = dict(os.environ, PYTHONWARNINGS="ignore")
    proc = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    log = proc.stdout or ""
    if proc.returncode != 0 or not (tdir / "transcript.json").exists():
        print("  whisper could not run (low RAM?):", log.strip()[-400:], flush=True)
        print("  continuing without whisper transcript; platform captions and frames are still used", flush=True)
        return None, []
    data = json.loads((tdir / "transcript.json").read_text(encoding="utf-8"))
    return data.get("language"), data.get("segments", [])


def load_transcription(outdir):
    p = outdir / "transcript" / "transcript.json"
    if not p.exists():
        return None, []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None, []
    return data.get("language"), data.get("segments", [])


def extract_frames(video, outdir, duration):
    frames_dir = outdir / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True)

    interval = max(FRAME_INTERVAL_MIN, (duration or 30) / MAX_FRAMES) if duration else FRAME_INTERVAL_MIN
    run([
        "ffmpeg", "-y", "-i", str(video),
        "-vf", f"fps=1/{interval:.3f},scale={THUMB_W}:-2",
        "-q:v", "3", str(frames_dir / "f_%03d.jpg"),
    ])
    frames = sorted(frames_dir.glob("f_*.jpg"))
    stamps = [round(i * interval, 1) for i in range(len(frames))]

    sheet_paths = []
    cols, rows = GRID
    per_sheet = cols * rows
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 22)
    except OSError:
        font = ImageFont.load_default()

    for si in range(0, len(frames), per_sheet):
        chunk = frames[si : si + per_sheet]
        imgs = [Image.open(p).convert("RGB") for p in chunk]
        tw = max(im.width for im in imgs)
        th = max(im.height for im in imgs)
        label_h = 32
        sheet = Image.new("RGB", (cols * tw, rows * (th + label_h)), (16, 16, 16))
        draw = ImageDraw.Draw(sheet)
        for j, (im, p) in enumerate(zip(imgs, chunk)):
            r, c = divmod(j, cols)
            x, y = c * tw, r * (th + label_h)
            sheet.paste(im, (x + (tw - im.width) // 2, y))
            t = stamps[si + j]
            label = f"{int(t // 60):02d}:{t % 60:05.2f}"
            draw.rectangle([x, y + th, x + 110, y + th + label_h], fill=(0, 0, 0))
            draw.text((x + 6, y + th + 3), label, fill=(255, 235, 60), font=font)
        out = frames_dir / f"contact_{si // per_sheet + 1:02d}.jpg"
        sheet.save(out, quality=85)
        sheet_paths.append(out.name)
    return interval, len(frames), sheet_paths


def human_duration(sec):
    sec = int(sec or 0)
    return f"{sec // 60}:{sec % 60:02d}"


def probe_duration(video):
    try:
        out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                   "-of", "default=nw=1:nk=1", str(video)])
        return float(out.strip().splitlines()[-1])
    except Exception:
        return 0


def build_analysis_template(vid, info, duration, lang):
    title = (info.get("title") or vid).strip()
    uploader = info.get("uploader") or info.get("channel") or "?"
    platform = platform_name(info)
    dur = f"{human_duration(duration)} ({round(duration, 2)} s)" if duration else "?"
    return f"""# {title}

- Video: `{vid}` ({platform})
- Autor: {uploader}
- Duración: {dur}
- Idioma detectado: {lang}
- Estado: pendiente

## Resumen

_(pendiente)_

## Transcripción limpia

_(pendiente: corrige nombres y términos con el texto en pantalla y la descripción)_

## Qué se ve en pantalla

_(pendiente: lee las hojas de contacto y describe escena por escena con marcas de tiempo)_

## Datos y recursos extraídos

_(pendiente: nombres, enlaces, herramientas, cifras, pasos, afirmaciones)_

## Estructura y técnicas

_(pendiente: gancho, ritmo, recursos visuales, CTA)_

## Puntos fuertes y débiles

_(pendiente)_

## Conclusiones y acciones

_(pendiente)_
"""


def relative_files(outdir):
    rel = []
    for sub in SUBDIRS:
        d = outdir / sub
        if d.exists():
            rel += [f"{sub}/{p.name}" for p in sorted(d.iterdir()) if p.is_file()]
    for p in sorted(outdir.glob("*")):
        if p.is_file():
            rel.append(p.name)
    return rel


def build_report(url, outdir, info, extract=True):
    vid = outdir.name
    ensure_layout(outdir)
    vid_path = find_video(outdir)
    duration = info.get("duration") or info.get("duration_string") or 0
    if isinstance(duration, str) or not duration:
        duration = probe_duration(vid_path)

    if extract:
        print(f"  transcribing with whisper '{MODEL_NAME}' ...", flush=True)
        lang, segs = transcribe(vid_path, outdir)
        interval, nframes, sheets = extract_frames(vid_path, outdir, duration)
    else:
        lang, segs = load_transcription(outdir)
        interval = max(FRAME_INTERVAL_MIN, (duration or 30) / MAX_FRAMES) if duration else FRAME_INTERVAL_MIN
        nframes = len(sorted((outdir / "frames").glob("f_*.jpg")))
        sheets = sorted(p.name for p in (outdir / "frames").glob("contact_*.jpg"))

    sub_tag, cues = pick_subtitle(outdir, lang)
    transcript = "\n".join(s["text"] for s in segs)
    platform = platform_name(info)

    analysis_path = outdir / "analysis.md"
    if not analysis_path.exists():
        analysis_path.write_text(build_analysis_template(vid, info, duration, lang or "?"), encoding="utf-8")
    analysis_text = analysis_path.read_text(encoding="utf-8", errors="replace").strip()
    status = "pending" if "_(pendiente" in analysis_text else "complete"

    lines = []
    lines.append(f"# Video {vid}")
    lines.append("")
    lines.append(f"- Platform: {platform}")
    lines.append(f"- URL: {url}")
    lines.append(f"- Title: {(info.get('title') or '').strip()}")
    lines.append(f"- Description: {(info.get('description') or '').strip() or '(none)'}")
    lines.append(f"- Uploader: {info.get('uploader') or info.get('channel') or info.get('uploader_id') or '?'}")
    lines.append(f"- Duration: {human_duration(duration)} ({round(duration, 2) if duration else '?'} s)")
    lines.append(f"- Upload date: {info.get('upload_date') or '?'}")
    lines.append(f"- Views/likes/comments: {info.get('view_count')} / {info.get('like_count')} / {info.get('comment_count')}")
    lines.append(f"- Whisper language: {lang or 'unavailable (whisper did not run)'}")
    lines.append(f"- Frames: {nframes} every {interval:.2f} s; contact sheets: {', '.join(sheets) or '(none)'}")
    lines.append(f"- Files: media/video.mp4, media/audio.wav, transcript/transcript.txt|.srt|.json, captions/, frames/, raw/, meta.json")
    lines.append(f"- Analysis: analysis.md ({status})")
    lines.append("")
    lines.append("## Transcript (Whisper)")
    lines.append("")
    lines.append(transcript if transcript else "_(empty)_")
    lines.append("")
    lines.append("## Timed transcript")
    lines.append("")
    lines.append("```")
    lines.extend(f"[{s['start']:6.1f}s] {s['text']}" for s in segs)
    lines.append("```")
    lines.append("")
    lines.append(f"## Platform captions ({sub_tag or 'none'})")
    lines.append("")
    if cues:
        lines.extend(f"- [{c['start']}] {c['text']}" for c in cues)
    else:
        lines.append("_(none)_")
    lines.append("")
    lines.append("## Análisis visual y estudio")
    lines.append("")
    lines.append("> Contenido curado en `analysis.md`. Se incrusta aquí al regenerar el reporte.")
    lines.append("")
    body = analysis_text
    if body.startswith("# "):
        parts = body.split("\n", 1)
        body = parts[1].lstrip("\n") if len(parts) > 1 else ""
    lines.append(body)
    (outdir / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    meta = {
        "schema_version": 1,
        "id": vid,
        "platform": platform,
        "url": url,
        "title": (info.get("title") or "").strip(),
        "description": (info.get("description") or "").strip(),
        "uploader": info.get("uploader") or info.get("channel") or info.get("uploader_id") or "?",
        "duration_s": round(float(duration), 2) if duration else None,
        "upload_date": info.get("upload_date"),
        "stats": {
            "views": info.get("view_count"),
            "likes": info.get("like_count"),
            "comments": info.get("comment_count"),
        },
        "language": lang,
        "frames": {"count": nframes, "interval_s": round(interval, 3), "sheets": sheets},
        "analysis": {"file": "analysis.md", "status": status},
        "files": relative_files(outdir),
    }
    (outdir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return segs


def rebuild(outdir):
    info_file = outdir / "raw" / "video.info.json"
    if info_file.exists():
        info = json.loads(info_file.read_text(encoding="utf-8", errors="replace"))
    else:
        meta_file = outdir / "meta.json"
        m = json.loads(meta_file.read_text(encoding="utf-8", errors="replace")) if meta_file.exists() else {}
        stats = m.get("stats") or {}
        info = {
            "id": m.get("id") or outdir.name,
            "title": m.get("title"),
            "description": m.get("description"),
            "uploader": m.get("uploader"),
            "extractor_key": m.get("platform"),
            "duration": m.get("duration_s"),
            "upload_date": m.get("upload_date"),
            "view_count": stats.get("views"),
            "like_count": stats.get("likes"),
            "comment_count": stats.get("comments"),
            "webpage_url": m.get("url"),
        }
    url = info.get("webpage_url") or f"https://{outdir.name}"
    build_report(url, outdir, info, extract=False)
    print(f"[{outdir.name}] rebuilt -> {outdir / 'report.md'}", flush=True)


def process(url, outdir_root, cookies_from_browser=None):
    import yt_dlp

    # Resolve the id first so we know the folder.
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noplaylist": True}) as ydl:
        probe = ydl.extract_info(url, download=False)
    vid = str(probe["id"])
    outdir = outdir_root / vid
    ensure_layout(outdir)
    print(f"[{vid}] downloading {url}", flush=True)
    info = download(url, outdir, cookies_from_browser)
    fetch_captions(url, outdir, info, cookies_from_browser)
    build_report(url, outdir, info)
    print(f"[{vid}] done -> {outdir / 'report.md'}", flush=True)
    return outdir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--cookies-from-browser", default=None)
    ap.add_argument("--rebuild", action="store_true", help="regenerate report.md and meta.json from existing files")
    args = ap.parse_args()
    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)
    failed = 0
    if args.rebuild:
        for item in args.urls:
            outdir = Path(item)
            if not outdir.exists():
                outdir = out_root / item
            try:
                rebuild(outdir)
            except Exception as e:
                failed += 1
                print(f"[FAIL] {outdir}: {e}", file=sys.stderr)
        sys.exit(1 if failed else 0)
    for url in args.urls:
        try:
            process(url, out_root, args.cookies_from_browser)
        except Exception as e:
            failed += 1
            print(f"[FAIL] {url}: {e}", file=sys.stderr)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
