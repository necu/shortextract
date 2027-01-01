#!/usr/bin/env python
"""Translate the extracted content of every video for free (no API key).

Translates the curated study (analysis.md), the Whisper transcript and the
platform captions into other languages and stores them under
extracts/<id>/translations/<lang>/ so the dashboard can switch language.

Providers (both free, no key, only stdlib HTTP):
  google   -> Google Translate public web endpoint (default; fast, good quality)
  mymemory -> MyMemory public API (used automatically as fallback)

Usage:
  .venv/Scripts/python.exe translate.py --to en
  .venv/Scripts/python.exe translate.py --to en fr pt --ids Y8IJi7iP5vk
  .venv/Scripts/python.exe translate.py --list
  .venv/Scripts/python.exe translate.py --to en --force --no-transcript

Options:
  --to CODE [CODE ...]   target language(s), e.g. en fr de pt it
  --ids ID [ID ...]      only these video folders (default: all)
  --study-from CODE      language of analysis.md (default: es)
  --force                translate again even if the output exists
  --no-transcript        skip the Whisper transcript
  --no-captions          skip the platform captions
  --provider NAME        google (default) or mymemory
  --list                 list common language codes and exit
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXTRACTS = ROOT / "extracts"
MAX_CHUNK = 3500

LANGS = {
    "en": "English", "es": "Español", "fr": "Français", "de": "Deutsch",
    "pt": "Português", "it": "Italiano", "nl": "Nederlands", "ru": "Русский",
    "uk": "Українська", "pl": "Polski", "cs": "Čeština", "ro": "Română",
    "sv": "Svenska", "da": "Dansk", "fi": "Suomi", "no": "Norsk",
    "el": "Ελληνικά", "tr": "Türkçe", "ar": "العربية", "he": "עברית",
    "fa": "فارسی", "hi": "हिन्दी", "bn": "বাংলা", "ur": "اردو",
    "id": "Bahasa Indonesia", "ms": "Bahasa Melayu", "vi": "Tiếng Việt",
    "th": "ไทย", "tl": "Filipino", "zh": "中文", "ja": "日本語", "ko": "한국어",
    "ca": "Català", "gl": "Galego", "eu": "Euskara", "hu": "Magyar",
    "bg": "Български", "sr": "Српски", "hr": "Hrvatski", "sk": "Slovenčina",
    "sl": "Slovenščina", "lt": "Lietuvių", "lv": "Latviešu", "et": "Eesti",
    "sw": "Kiswahili", "ta": "தமிழ்", "te": "తెలుగు",
}

UA = {"User-Agent": "Mozilla/5.0 (shortextract translate.py)"}
_cache: dict[tuple[str, str, str], str] = {}
_requests = 0


class TranslateError(RuntimeError):
    pass


# ---------- providers ----------

def _http_text(url: str, data: bytes | None = None, timeout: int = 25) -> str:
    global _requests
    headers = dict(UA)
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    last: Exception | None = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                _requests += 1
                return r.read().decode("utf-8", errors="replace")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last = e
            time.sleep(1.2 * (attempt + 1))
    raise TranslateError(f"request failed: {last}")


def _google(text: str, sl: str, tl: str) -> str:
    params = urllib.parse.urlencode({"client": "gtx", "sl": sl, "tl": tl, "dt": "t", "q": text}).encode("utf-8")
    raw = _http_text("https://translate.googleapis.com/translate_a/single", data=params)
    data = json.loads(raw)
    if not data or not data[0]:
        raise TranslateError("google: empty response")
    return "".join(seg[0] for seg in data[0] if seg and seg[0])


def _split_bytes(text: str, limit: int = 420) -> list[str]:
    """Split text into peaces below `limit` bytes, preferring spaces."""
    pieces: list[str] = []
    cur = ""
    for word in text.split(" "):
        while len(word.encode("utf-8")) > limit:
            cut = len(word) // 2
            pieces.append(word[:cut])
            word = word[cut:]
        candidate = f"{cur} {word}".strip()
        if cur and len(candidate.encode("utf-8")) > limit:
            pieces.append(cur)
            cur = word
        else:
            cur = candidate
    if cur:
        pieces.append(cur)
    return pieces


def _mymemory(text: str, sl: str, tl: str) -> str:
    out = []
    for part in _split_bytes(text.replace("\n", " ")):
        params = urllib.parse.urlencode({"q": part, "langpair": f"{sl}|{tl}"}).encode("utf-8")
        raw = _http_text("https://api.mymemory.translated.net/get?" + params.decode("utf-8"))
        data = json.loads(raw)
        if str(data.get("responseStatus")) != "200":
            raise TranslateError(f"mymemory: {data.get('responseStatus')} {data.get('responseDetails')}")
        text_out = (data.get("responseData") or {}).get("translatedText") or ""
        if not text_out:
            raise TranslateError("mymemory: empty response")
        out.append(text_out)
    return " ".join(out)


def translate_raw(text: str, sl: str, tl: str, provider: str = "google") -> str:
    """Translate plain text (keeps placeholders and newlines)."""
    if not text.strip() or sl == tl:
        return text
    if len(text) > 4500 and "\n" not in text:
        # very long single line: cut at sentence boundaries and join back
        parts: list[str] = []
        cur = ""
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            if cur and len(cur) + len(sentence) + 1 > 4000:
                parts.append(cur)
                cur = sentence
            else:
                cur = f"{cur} {sentence}".strip()
        if cur:
            parts.append(cur)
        return " ".join(translate_raw(p, sl, tl, provider) for p in parts)
    key = (sl, tl, text)
    if key in _cache:
        return _cache[key]
    errors = []
    order = ["google", "mymemory"] if provider == "google" else ["mymemory", "google"]
    for name in order:
        try:
            out = _google(text, sl, tl) if name == "google" else _mymemory(text, sl, tl)
            _cache[key] = out
            return out
        except Exception as e:  # try the next provider
            errors.append(f"{name}: {e}")
    raise TranslateError(" | ".join(errors))


# ---------- markdown ----------

_INLINE = re.compile(
    r"(?P<code>`[^`\n]+`)"                            # inline code
    r"|(?P<url>https?://[^\s)\]>]+)"                  # raw URL
    r"|(?P<linkurl>(?<=\]\()https?://[^)\s]+(?=\)))"  # URL inside a markdown link
    r"|(?P<ts>\b\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?\b)"  # timestamps
)


def protect(text: str) -> tuple[str, list[str]]:
    saved: list[str] = []

    def repl(m: re.Match) -> str:
        saved.append(m.group(0))
        return f"@@{len(saved) - 1}@@"

    return _INLINE.sub(repl, text), saved


def restore(text: str, saved: list[str]) -> str:
    for i, original in enumerate(saved):
        text = text.replace(f"@@{i}@@", original)
    return text


def _fix_md_spacing(text: str) -> str:
    """Repair markers the translator may glue to the following word (e.g. '#Title')."""
    text = re.sub(r"^(#{1,6})(?=[^\s#])", r"\1 ", text)
    text = re.sub(r"^([-*+])(?=[^\s*+])", r"\1 ", text)
    text = re.sub(r"^(\d+\.)(?=[^\s\d])", r"\1 ", text)
    return text


def translate_markdown(md: str, sl: str, tl: str, provider: str = "google") -> str:
    """Translate markdown keeping headings, lists, tables, code fences and links."""
    lines = md.replace("\r\n", "\n").split("\n")
    out = list(lines)
    fence = False
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("```"):
            fence = not fence
            i += 1
            continue
        if fence or not stripped:
            i += 1
            continue

        # Gather up to 40 translatable lines (skipping blanks) under MAX_CHUNK.
        group: list[tuple[int, str, list[str]]] = []
        size = 0
        j = i
        while j < n and len(group) < 40:
            ln = lines[j]
            st = ln.strip()
            if st.startswith("```"):
                break
            if not st:
                j += 1
                continue
            protected, saved = protect(ln)
            if group and size + len(protected) + 1 > MAX_CHUNK:
                break
            group.append((j, protected, saved))
            size += len(protected) + 1
            j += 1
        if not group:
            i += 1
            continue

        payload = "\n".join(p for _, p, _ in group)
        translated = translate_raw(payload, sl, tl, provider)
        parts = translated.split("\n")
        if len(parts) == len(group):
            for (line_no, _, saved), part in zip(group, parts):
                out[line_no] = _fix_md_spacing(restore(part, saved))
        else:
            # Line mapping broke: translate each line on its own (keeps the structure).
            for line_no, protected, saved in group:
                out[line_no] = _fix_md_spacing(restore(translate_raw(protected, sl, tl, provider).strip("\n"), saved))
        i = j if j > i else i + 1
    return "\n".join(out)


# ---------- transcript / captions ----------

def _translate_lines(texts: list[str], sl: str, tl: str, provider: str) -> list[str]:
    """Translate parallel lines (segments/cues) preserving the 1:1 mapping."""
    result: list[str] = []
    i, n = 0, len(texts)
    while i < n:
        group: list[str] = []
        size = 0
        while i + len(group) < n and len(group) < 60:
            t = texts[i + len(group)].replace("\n", " ").strip()
            if group and size + len(t) + 1 > MAX_CHUNK:
                break
            group.append(t)
            size += len(t) + 1
            if len(t) > MAX_CHUNK:  # single huge line: handle alone
                break
        payload = "\n".join(group)
        if not any(group):
            result.extend([""] * len(group))
        else:
            parts = translate_raw(payload, sl, tl, provider).split("\n")
            if len(parts) == len(group):
                result.extend(p.strip() for p in parts)
            else:
                result.extend(translate_raw(t, sl, tl, provider).strip() if t else "" for t in group)
        i += len(group)
    return result


def translate_segments(segments: list[dict], sl: str, tl: str, provider: str = "google") -> list[dict]:
    """Translate transcript segments, preserving start/end."""
    out = [dict(s) for s in segments]
    texts = [str(s.get("text") or "") for s in segments]
    for seg, text in zip(out, _translate_lines(texts, sl, tl, provider)):
        seg["text"] = text
    return out


_SRT_TIME = re.compile(r"^(\d{2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,.]\d{3})")


def parse_srt_blocks(raw: str) -> list[tuple[str, str, str]]:
    cues = []
    for block in re.split(r"\n\s*\n", raw.replace("\r\n", "\n")):
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        for k, line in enumerate(lines):
            m = _SRT_TIME.match(line)
            if m:
                text = " ".join(lines[k + 1:]).strip()
                if text:
                    cues.append((m.group(1), m.group(2), text))
                break
    return cues


def write_srt(path: Path, cues: list[tuple[str, str, str]]) -> None:
    blocks = [f"{idx}\n{start} --> {end}\n{text}\n" for idx, (start, end, text) in enumerate(cues, 1)]
    path.write_text("\n".join(blocks), encoding="utf-8")


def caption_source(cdir: Path) -> tuple[str | None, Path | None]:
    if not cdir.exists():
        return None, None
    srts = sorted(cdir.glob("video*.srt"))
    if not srts:
        return None, None
    chosen = srts[0]
    tag = chosen.stem.split(".", 1)[1] if "." in chosen.stem else ""
    lang = re.split(r"[-_]", tag)[0].lower() if tag else None
    return lang, chosen


# ---------- per video ----------

def _needs_write(target: Path, source: Path, force: bool) -> bool:
    return force or not target.exists() or target.stat().st_mtime < source.stat().st_mtime


def translate_video(vd: Path, targets: list[str], study_from: str, provider: str, force: bool, do_transcript: bool, do_captions: bool) -> list[str]:
    meta = json.loads((vd / "meta.json").read_text(encoding="utf-8"))
    transcript_src = (meta.get("language") or "").lower() or None
    cap_lang, cap_path = caption_source(vd / "captions")
    analysis_path = vd / "analysis.md"
    notes = []

    for tl in targets:
        tdir = vd / "translations" / tl
        tdir.mkdir(parents=True, exist_ok=True)

        # 1) study (analysis.md)
        if analysis_path.exists() and tl != study_from:
            target = tdir / "analysis.md"
            if _needs_write(target, analysis_path, force):
                md = analysis_path.read_text(encoding="utf-8", errors="replace")
                target.write_text(translate_markdown(md, study_from, tl, provider), encoding="utf-8")
                notes.append(f"{tl}/analysis.md")
            else:
                notes.append(f"{tl}/analysis.md (cached)")

        # 2) Whisper transcript
        tj = vd / "transcript" / "transcript.json"
        if do_transcript and tj.exists() and transcript_src and transcript_src != tl:
            target = tdir / "transcript.json"
            if _needs_write(target, tj, force):
                data = json.loads(tj.read_text(encoding="utf-8"))
                data["segments"] = translate_segments(data.get("segments") or [], transcript_src, tl, provider)
                data["language"] = tl
                data["translated_from"] = transcript_src
                target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                notes.append(f"{tl}/transcript.json")

        # 3) platform captions
        if do_captions and cap_path and cap_lang and cap_lang != tl:
            target = tdir / "captions.srt"
            if _needs_write(target, cap_path, force):
                cues = parse_srt_blocks(cap_path.read_text(encoding="utf-8", errors="replace"))
                if cues:
                    translated = _translate_lines([c[2] for c in cues], cap_lang, tl, provider)
                    new_cues = [(c[0], c[1], translated[k] if translated[k] else c[2]) for k, c in enumerate(cues)]
                    write_srt(target, new_cues)
                    notes.append(f"{tl}/captions.srt")

    return notes


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Translate extracted content for free (study, transcript, subtitles).")
    ap.add_argument("--to", nargs="+", default=[], metavar="CODE", help="target language codes (e.g. en fr de)")
    ap.add_argument("--ids", nargs="+", default=[], metavar="ID", help="only translate these video ids")
    ap.add_argument("--study-from", default="es", metavar="CODE", help="language of analysis.md (default: es)")
    ap.add_argument("--force", action="store_true", help="translate again even if the output exists")
    ap.add_argument("--no-transcript", action="store_true", help="skip the Whisper transcript")
    ap.add_argument("--no-captions", action="store_true", help="skip the platform captions")
    ap.add_argument("--provider", choices=["google", "mymemory"], default="google")
    ap.add_argument("--list", action="store_true", help="list common language codes and exit")
    args = ap.parse_args()

    if args.list:
        for code, name in LANGS.items():
            print(f"{code:3} {name}")
        return
    if not args.to:
        ap.error("indica al menos un idioma destino con --to CODE (por ejemplo: --to en)")

    targets = []
    for code in args.to:
        code = code.lower()
        if code not in targets:
            targets.append(code)
    if not targets:
        return

    folders = [d for d in sorted(EXTRACTS.iterdir()) if d.is_dir() and (d / "meta.json").exists()]
    if args.ids:
        wanted = set(args.ids)
        folders = [d for d in folders if d.name in wanted]
        missing = wanted - {d.name for d in folders}
        if missing:
            print("no encontrados:", ", ".join(sorted(missing)))

    t0 = time.time()
    total = 0
    for vd in folders:
        tv = time.time()
        notes = translate_video(vd, targets, args.study_from, args.provider, args.force, not args.no_transcript, not args.no_captions)
        total += len(notes)
        print(f"{vd.name}: {', '.join(notes) if notes else 'nada que traducir'} ({time.time() - tv:.1f} s)")
    print(f"listo: {len(folders)} videos, {total} archivos escritos en {time.time() - t0:.1f} s ({_requests} peticiones)")
    print("Ahora ejecuta: .venv/Scripts/python.exe dashboard/build.py")


if __name__ == "__main__":
    main()
