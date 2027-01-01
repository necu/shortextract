#!/usr/bin/env python
"""Serve the built dashboard (dashboard/dist) with SPA fallback and the real
extracts/ folder mounted at /extracts/.

Usage: .venv/Scripts/python.exe dashboard/serve.py [--port 8000]
"""
import argparse
import http.server
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DIST = HERE / "dist"
EXTRACTS = (ROOT / "extracts").resolve()


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIST), **kwargs)

    def log_message(self, fmt, *args):
        pass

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
        last = route.rsplit("/", 1)[-1]
        if not route.startswith("/extracts/") and "." not in last:
            candidate = DIST / route.lstrip("/")
            if not candidate.exists() or candidate.is_dir():
                self.path = "/index.html"
        return super().do_GET()

    def do_HEAD(self):
        route = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        last = route.rsplit("/", 1)[-1]
        if not route.startswith("/extracts/") and "." not in last:
            candidate = DIST / route.lstrip("/")
            if not candidate.exists() or candidate.is_dir():
                self.path = "/index.html"
        return super().do_HEAD()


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
