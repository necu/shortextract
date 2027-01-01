#!/usr/bin/env python
"""Serve the built dashboard (dashboard/dist) with SPA fallback and the real
extracts/ folder mounted at /extracts/.

Also exposes a tiny persistence API so notes, checklist, watched, columns and
preferences live in physical files instead of the browser:
  GET  /api/state  -> dashboard/data/state.json (or {} when it does not exist)
  POST /api/state  -> saves dashboard/data/state.json and exports every
                      video's notes/review to extracts/<id>/notes.md

Usage: .venv/Scripts/python.exe dashboard/serve.py [--port 8000]
"""
import argparse
import http.server
import json
import re
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DIST = HERE / "dist"
EXTRACTS = (ROOT / "extracts").resolve()
STATE_FILE = HERE / "data" / "state.json"
STATE_KEYS = ("prefs", "notes", "checks", "watched", "columns")
MAX_BODY = 2_000_000
SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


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
            candidate = (EXTRACTS / rel).resolve()
            try:
                candidate.relative_to(EXTRACTS)
            except ValueError:
                return str(DIST / "__forbidden__")
            return str(candidate)
        return super().translate_path(path)

    def do_GET(self):
        route = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        if route == "/api/state":
            return self._send_json(200, read_state())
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

    def do_POST(self):
        route = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        if route != "/api/state":
            return self._send_json(404, {"ok": False, "error": "not found"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > MAX_BODY:
                return self._send_json(413, {"ok": False, "error": "cuerpo vacío o demasiado grande"})
            raw = json.loads(self.rfile.read(length).decode("utf-8"))
            state = sanitize_state(raw)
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
