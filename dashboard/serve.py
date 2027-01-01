#!/usr/bin/env python
"""Serve the built dashboard (dashboard/dist) with SPA fallback and the real
extracts/ folder mounted at /extracts/.

Also exposes a tiny persistence API so notes, checklist, watched, columns and
preferences live in physical files instead of the browser:
  GET  /api/state  -> dashboard/data/state.json (or {} when it does not exist)
  POST /api/state  -> saves dashboard/data/state.json and exports every
                      video's notes/review to extracts/<id>/notes.md
  POST /api/analyze -> queue a local analysis job (dashboard/jobs.py)
  GET  /api/jobs[/<id>] and /api/jobs/<id>/events (SSE progress)
  GET  /api/search?q= -> full-text search over dashboard/public/data.json
  GET  /api/health -> server status

Usage: .venv/Scripts/python.exe dashboard/serve.py [--port 8000]
"""
import argparse
import http.server
import json
import queue
import re
import sys
import unicodedata
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
DIST = HERE / "dist"
EXTRACTS = (ROOT / "extracts").resolve()
STATE_FILE = HERE / "data" / "state.json"
PUBLIC_DATA = HERE / "public" / "data.json"
STATE_KEYS = ("prefs", "notes", "checks", "watched", "columns")
MAX_BODY = 2_000_000
SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")

CSP = (
    "default-src 'self'; script-src 'self'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data: blob:; "
    "media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
)

# Set in main(); tests may replace it with a JobManager in a temp folder.
MANAGER = None


# ---------- search ----------

def _fold_map(text: str) -> tuple[str, list[int]]:
    """Case/accent-insensitive fold that remembers each folded char's origin index."""
    out: list[str] = []
    idx: list[int] = []
    for i, ch in enumerate(text):
        for c in unicodedata.normalize("NFD", ch):
            if unicodedata.category(c) == "Mn":
                continue
            out.append(c.lower())
            idx.append(i)
    return "".join(out), idx


def fold(text: str) -> str:
    return _fold_map(text)[0]


def _snippet(text: str, tokens: list[str], radius: int = 60) -> str:
    folded, idx = _fold_map(text)
    pos = -1
    for tok in tokens:
        pos = folded.find(tok)
        if pos >= 0:
            break
    if pos < 0:
        return text[: radius * 2].strip()
    start_orig = idx[max(0, pos - radius)]
    end_pos = min(len(folded) - 1, pos + radius)
    end_orig = idx[end_pos] + 1
    snippet = " ".join(text[start_orig:end_orig].split())
    prefix = "…" if start_orig > 0 else ""
    suffix = "…" if end_orig < len(text) else ""
    return prefix + snippet + suffix


def _strip_md(raw: str) -> str:
    text = re.sub(r"```.*?```", " ", raw, flags=re.S)
    text = re.sub(r"[#*_`>\[\]()|]", " ", text)
    return " ".join(text.split())


_search_cache: dict = {"mtime": None, "docs": None}


def _load_search_docs() -> list[dict] | None:
    if not PUBLIC_DATA.exists():
        return None
    mtime = PUBLIC_DATA.stat().st_mtime
    if _search_cache["mtime"] == mtime and _search_cache["docs"] is not None:
        return _search_cache["docs"]
    try:
        data = json.loads(PUBLIC_DATA.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return None
    docs = []
    for v in data.get("videos") or []:
        raw_sections = v.get("sections") or []
        if isinstance(raw_sections, dict):
            raw_sections = list(raw_sections.values())
        study_parts = []
        for sec in raw_sections:
            if isinstance(sec, dict):
                study_parts.append(str(sec.get("raw") or sec.get("body") or sec.get("text") or ""))
            else:
                study_parts.append(str(sec))
        tr_parts = []
        for tr in (v.get("translations") or {}).values():
            tr_parts.append(str((tr or {}).get("summary") or ""))
        segs = v.get("transcript") or []
        trans = " ".join(str(s.get("text") or "") for s in segs if isinstance(s, dict))
        cues = ((v.get("captions") or {}).get("cues")) or []
        caps = " ".join(str(c.get("text") or "") for c in cues if isinstance(c, dict))
        docs.append(
            {
                "id": v.get("id"),
                "title": v.get("title") or v.get("id"),
                "platform": v.get("platform") or "",
                "uploader": v.get("uploader") or "",
                "thumbnail": v.get("thumbnail") or "",
                "upload_date": v.get("upload_date") or "",
                "fields": [
                    ("título", 5, str(v.get("title") or "")),
                    ("resumen", 3, f"{v.get('summary') or ''} {' '.join(tr_parts)}".strip()),
                    ("estudio", 2, _strip_md("\n".join(study_parts))),
                    ("transcripción", 1, trans),
                    ("subtítulos", 1, caps),
                ],
            }
        )
    _search_cache["mtime"] = mtime
    _search_cache["docs"] = docs
    return docs


def _match_field(name: str, weight: int, text: str, query_folded: str, tokens: list[str]) -> tuple[int, dict] | None:
    if not text:
        return None
    folded = fold(text)
    if query_folded and query_folded in folded:
        return weight, {"name": name, "match": _snippet(text, [query_folded])}
    if tokens and all(tok in folded for tok in tokens):
        return weight, {"name": name, "match": _snippet(text, tokens)}
    # Multi-word queries may spread across fields: list the fields with any term.
    hits = [tok for tok in tokens if tok in folded]
    if hits:
        return max(1, weight - 1), {"name": name, "match": _snippet(text, hits)}
    return None


def search_videos(q: str) -> tuple[int, list[dict]]:
    docs = _load_search_docs()
    if docs is None:
        raise FileNotFoundError("dashboard/public/data.json no existe; ejecuta dashboard/build.py")
    query_folded = fold(q.strip())
    tokens = [t for t in query_folded.split() if t]
    results = []
    for d in docs:
        hay = fold(" ".join(text for _, _, text in d["fields"]))
        if query_folded not in hay and not all(tok in hay for tok in tokens):
            continue
        score = 0
        matched = []
        for name, weight, text in d["fields"]:
            hit = _match_field(name, weight, text, query_folded, tokens)
            if hit:
                score += hit[0]
                matched.append(hit[1])
        if not matched:
            continue
        results.append(
            {
                "id": d["id"],
                "title": d["title"],
                "platform": d["platform"],
                "uploader": d["uploader"],
                "thumbnail": d["thumbnail"],
                "upload_date": d["upload_date"],
                "score": score,
                "fields": matched,
            }
        )
    results.sort(key=lambda r: (-r["score"], str(r.get("upload_date") or "")), reverse=False)
    return len(results), results


# ---------- disk state ----------

def read_state() -> dict:
    if not STATE_FILE.exists():
        return {}
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def sanitize_state(raw) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("el estado debe ser un objeto JSON")
    out: dict = {}
    prefs = raw.get("prefs")
    if isinstance(prefs, dict):
        out["prefs"] = {str(k): v for k, v in prefs.items() if isinstance(v, (str, int, float, bool)) or v is None}
    for key in ("notes", "checks"):
        val = raw.get(key)
        if isinstance(val, dict):
            clean = {}
            for vid, items in val.items():
                if not SAFE_ID.match(str(vid)) or not isinstance(items, list):
                    continue
                clean[str(vid)] = [x for x in items if isinstance(x, (str, dict))]
            out[key] = clean
    watched = raw.get("watched")
    if isinstance(watched, dict):
        out["watched"] = {str(v): bool(b) for v, b in watched.items() if SAFE_ID.match(str(v))}
    columns = raw.get("columns")
    if columns is None:
        out["columns"] = None
    elif isinstance(columns, list):
        out["columns"] = [str(c) for c in columns if isinstance(c, str)]
    return out


def video_title(vd: Path) -> str:
    ap = vd / "analysis.md"
    if ap.exists():
        for line in ap.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    meta = vd / "meta.json"
    if meta.exists():
        try:
            title = json.loads(meta.read_text(encoding="utf-8")).get("title")
            if title:
                return str(title).strip()
        except Exception:
            pass
    return vd.name


def export_notes(state: dict) -> list[str]:
    """Write extracts/<id>/notes.md for videos that have notes, checklist or watched."""
    notes = state.get("notes") or {}
    checks = state.get("checks") or {}
    watched = state.get("watched") or {}
    written: list[str] = []
    for vd in sorted(p for p in EXTRACTS.iterdir() if p.is_dir() and (p / "meta.json").exists()):
        vid = vd.name
        mine = [n for n in (notes.get(vid) or []) if isinstance(n, dict) and str(n.get("text") or "").strip()]
        done = [c for c in (checks.get(vid) or []) if isinstance(c, str)]
        is_watched = bool(watched.get(vid))
        target = vd / "notes.md"
        if not mine and not done and not is_watched:
            if target.exists():
                target.unlink()
            continue
        lines = [f"# Notas y revisión · {video_title(vd)}", ""]
        lines.append(f"- Video: `{vid}`")
        lines.append(f"- Revisado: {'sí' if is_watched else 'no'}")
        lines.append(f"- Checklist: {len(done)} pasos marcados")
        lines.append("")
        if done:
            lines.append("## Checklist")
            lines.append("")
            for step in done:
                lines.append(f"- [x] {step}")
            lines.append("")
        if mine:
            lines.append("## Notas")
            lines.append("")
            for n in mine:
                date = str(n.get("date") or "").strip()
                lines.append(f"### {date or 's/f'}")
                lines.append("")
                lines.append(str(n.get("text") or "").strip())
                lines.append("")
        target.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
        written.append(str(target))
    return written


def write_state(state: dict) -> list[str]:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".json.tmp")
    payload = {key: state.get(key) for key in STATE_KEYS if key in state}
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(STATE_FILE)
    return export_notes(state)


# ---------- HTTP handler ----------

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIST), **kwargs)

    def log_message(self, fmt, *args):
        pass

    def end_headers(self):
        if not getattr(self, "_range_sent", False):
            self.send_header("Accept-Ranges", "bytes")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", CSP)
        super().end_headers()

    def _serve_range(self, head: bool = False) -> bool:
        """Serve a single byte range (206) so <video> can seek. Returns True if handled."""
        rng = self.headers.get("Range")
        if not rng:
            return False
        m = re.match(r"bytes=(\d*)-(\d*)", rng.strip())
        if not m or (m.group(1) == "" and m.group(2) == ""):
            return False
        path = Path(self.translate_path(self.path))
        if not path.is_file():
            return False
        size = path.stat().st_size
        if m.group(1) == "":
            length = int(m.group(2))
            start = max(0, size - length)
            end = size - 1
        else:
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else size - 1
        end = min(end, size - 1)
        if start >= size or start > end:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self._range_sent = True
            self.end_headers()
            return True
        length = end - start + 1
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(length))
        self.send_header("Last-Modified", self.date_time_string(path.stat().st_mtime))
        self._range_sent = True
        self.end_headers()
        if not head:
            try:
                with open(path, "rb") as f:
                    f.seek(start)
                    remaining = length
                    while remaining > 0:
                        chunk = f.read(min(64 * 1024, remaining))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass
        return True

    def _send_json(self, status: int, payload) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def translate_path(self, path):
        parsed = urllib.parse.urlsplit(path)
        p = urllib.parse.unquote(parsed.path)
        if p.startswith("/extracts/"):
            rel = p[len("/extracts/"):]
            base = EXTRACTS.resolve()
            candidate = (base / rel).resolve()
            try:
                candidate.relative_to(base)
            except ValueError:
                return str(DIST / "__forbidden__")
            return str(candidate)
        return super().translate_path(path)

    def _serve_sse(self, job_id: str) -> None:
        mgr = MANAGER
        if mgr is None or not mgr.exists(job_id):
            return self._send_json(404, {"ok": False, "error": "trabajo no encontrado"})
        snap = mgr.snapshot(job_id)
        if snap is None:
            return self._send_json(404, {"ok": False, "error": "trabajo no encontrado"})
        q: queue.Queue = queue.Queue(maxsize=50)
        mgr.subscribe(job_id, q)
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.send_header("X-Accel-Buffering", "no")
            self._range_sent = True
            self.end_headers()

            def send(item: dict) -> None:
                payload = json.dumps(item, ensure_ascii=False)
                self.wfile.write(f"event: update\ndata: {payload}\n\n".encode("utf-8"))
                self.wfile.flush()

            send(snap)
            if snap.get("status") in ("done", "error"):
                return
            last_sent = snap.get("updated_at")
            while True:
                try:
                    item = q.get(timeout=15)
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    continue
                send(item)
                last_sent = item.get("updated_at")
                if item.get("status") in ("done", "error"):
                    break
                if item.get("updated_at") != last_sent:
                    continue
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            mgr.unsubscribe(job_id, q)

    def do_GET(self):
        route = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        if route == "/api/state":
            return self._send_json(200, read_state())
        if route == "/api/health":
            mgr = MANAGER
            count = sum(1 for p in EXTRACTS.iterdir() if p.is_dir() and (p / "meta.json").exists()) if EXTRACTS.exists() else 0
            return self._send_json(
                200,
                {"ok": True, "jobs_active": mgr.active_count() if mgr else 0, "extracts": count, "state_file": STATE_FILE.exists()},
            )
        if route == "/api/jobs":
            mgr = MANAGER
            return self._send_json(200, {"ok": True, "jobs": mgr.list_jobs() if mgr else []})
        m = re.match(r"^/api/jobs/([^/]+)(/events)?$", route)
        if m:
            job_id, is_events = m.group(1), bool(m.group(2))
            mgr = MANAGER
            if not SAFE_ID.match(job_id) or mgr is None or not mgr.exists(job_id):
                return self._send_json(404, {"ok": False, "error": "trabajo no encontrado"})
            if is_events:
                return self._serve_sse(job_id)
            return self._send_json(200, {"ok": True, "job": mgr.snapshot(job_id)})
        if route == "/api/search":
            q = (query.get("q") or [""])[0].strip()[:120]
            if len(q) < 2:
                return self._send_json(400, {"ok": False, "error": "escribe al menos 2 caracteres"})
            try:
                total, results = search_videos(q)
            except FileNotFoundError as e:
                return self._send_json(503, {"ok": False, "error": str(e)})
            return self._send_json(200, {"ok": True, "q": q, "total": total, "results": results})
        if route.startswith("/api/"):
            return self._send_json(404, {"ok": False, "error": "not found"})
        last = route.rsplit("/", 1)[-1]
        if not route.startswith("/extracts/") and "." not in last:
            candidate = DIST / route.lstrip("/")
            if not candidate.exists() or candidate.is_dir():
                self.path = "/index.html"
        if self._serve_range(head=False):
            return
        return super().do_GET()

    def do_HEAD(self):
        route = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        last = route.rsplit("/", 1)[-1]
        if not route.startswith("/extracts/") and "." not in last:
            candidate = DIST / route.lstrip("/")
            if not candidate.exists() or candidate.is_dir():
                self.path = "/index.html"
        if self._serve_range(head=True):
            return
        return super().do_HEAD()

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            raise ValueError("cuerpo vacío o demasiado grande")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _method_not_allowed(self):
        self.send_response(405)
        self.send_header("Allow", "GET, HEAD, POST")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        body = json.dumps({"ok": False, "error": "método no permitido"}).encode("utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _method_not_allowed

    def do_POST(self):
        route = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        if route == "/api/analyze":
            mgr = MANAGER
            if mgr is None:
                return self._send_json(503, {"ok": False, "error": "gestor de trabajos no disponible"})
            try:
                import jobs

                payload = self._read_json_body()
                url, langs = jobs.validate_request(payload)
            except Exception as e:
                return self._send_json(400, {"ok": False, "error": str(e)})
            try:
                job = mgr.create(url, langs)
            except Exception as e:
                import jobs

                if isinstance(e, jobs.CapacityError):
                    return self._send_json(429, {"ok": False, "error": str(e)})
                return self._send_json(500, {"ok": False, "error": str(e)})
            return self._send_json(202, {"ok": True, "job": job})
        if route != "/api/state":
            return self._send_json(404, {"ok": False, "error": "not found"})
        try:
            state = sanitize_state(self._read_json_body())
        except Exception as e:
            return self._send_json(400, {"ok": False, "error": str(e)})
        try:
            files = write_state(state)
        except Exception as e:
            return self._send_json(500, {"ok": False, "error": f"no se pudo guardar: {e}"})
        return self._send_json(200, {"ok": True, "state": str(STATE_FILE), "notes_files": files})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    if not (DIST / "index.html").exists():
        raise SystemExit("dashboard/dist no existe. Ejecuta: cd dashboard && bun run build")
    global MANAGER
    import jobs

    MANAGER = jobs.JobManager()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Shortextract dashboard: http://127.0.0.1:{args.port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
