#!/usr/bin/env python
"""Local analysis jobs for the shortextract dashboard.

A job runs the extraction pipeline in a single background thread, then waits
for a human/agent to write extracts/<id>/analysis.md, and finally rebuilds the
report, translations, dashboard data and context pack.

No shell is ever invoked: every step calls Python functions from extract.py,
translate.py and context.py. Freebuff CLI is never launched from here.
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

JOBS_DIR = HERE / "data" / "jobs"
EXTRACTS = (ROOT / "extracts").resolve()
MAX_ACTIVE = 3
MAX_URL = 2048
MAX_LANGS = 6
MAX_LOG_LINES = 40
POLL_SECONDS = 2.0
DEFAULT_ANALYSIS_TIMEOUT = 6 * 3600
ID_RE = re.compile(r"^[a-f0-9]{12}$")
LANG_RE = re.compile(r"^[a-z]{2,3}$")
TERMINAL = ("done", "error")
ACTIVE = ("queued", "running", "awaiting_analysis")

# Order matters: translations run after the study exists so they are not stale.
STEP_DEFS = [
    ("probe", "Resolver el video"),
    ("download", "Descargar video y audio"),
    ("captions", "Bajar subtítulos de la plataforma"),
    ("transcribe_frames", "Transcribir y extraer fotogramas"),
    ("sources", "Preparar instrucciones para el agente"),
    ("wait_analysis", "Esperar analysis.md"),
    ("translate", "Traducir a los idiomas pedidos"),
    ("finalize", "Regenerar reporte, dashboard y contexto"),
    ("review", "Revisar la carpeta"),
]


class ValidationError(ValueError):
    pass


class CapacityError(RuntimeError):
    pass


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_request(data) -> tuple[str, list[str]]:
    if not isinstance(data, dict):
        raise ValidationError("el cuerpo debe ser un objeto JSON")
    url = data.get("url")
    if not isinstance(url, str) or not url.strip():
        raise ValidationError("falta la URL del video")
    url = url.strip()
    if len(url) > MAX_URL:
        raise ValidationError(f"la URL supera {MAX_URL} caracteres")
    if not re.match(r"^https?://[^\s/]+", url, re.I):
        raise ValidationError("la URL debe empezar por http:// o https://")
    langs_raw = data.get("langs") or []
    if not isinstance(langs_raw, list):
        raise ValidationError("langs debe ser una lista de códigos de idioma")
    langs: list[str] = []
    for item in langs_raw:
        if not isinstance(item, str) or not LANG_RE.match(item.strip().lower()):
            raise ValidationError("cada idioma debe ser un código de 2 o 3 letras (en, fr, pt…)")
        code = item.strip().lower()
        if code not in langs:
            langs.append(code)
    if len(langs) > MAX_LANGS:
        raise ValidationError(f"como máximo {MAX_LANGS} idiomas por trabajo")
    return url, langs


def analysis_complete(text: str) -> bool:
    """True when analysis.md looks written by an agent (not the pending template)."""
    if not text or "_(pendiente" in text:
        return False
    return re.search(r"(?m)^#\s+\S", text) is not None


def _tail(text: str, n: int = MAX_LOG_LINES) -> str:
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    return "\n".join(lines[-n:])


class JobManager:
    def __init__(self, jobs_dir: Path | None = None, extracts: Path | None = None, analysis_timeout: float = DEFAULT_ANALYSIS_TIMEOUT, max_workers: int = 1):
        self.jobs_dir = Path(jobs_dir) if jobs_dir else JOBS_DIR
        self.extracts = Path(extracts) if extracts else EXTRACTS
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self.analysis_timeout = analysis_timeout
        self._lock = threading.RLock()
        self._cond = threading.Condition(self._lock)
        self._jobs: dict[str, dict] = {}
        self._subs: dict[str, list] = {}
        self._logbuf = io.StringIO()
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="job")
        self._load()

    # ---------- persistence ----------
    def _job_path(self, job_id: str) -> Path:
        if not ID_RE.match(job_id or ""):
            raise ValidationError("id de trabajo no válido")
        return self.jobs_dir / f"{job_id}.json"

    def _load(self) -> None:
        for p in sorted(self.jobs_dir.glob("*.json")):
            if not ID_RE.match(p.stem):
                continue
            try:
                job = json.loads(p.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                continue
            if not isinstance(job, dict) or not ID_RE.match(str(job.get("id") or "")):
                continue
            if job.get("status") in ACTIVE:
                job["status"] = "error"
                job["error"] = "interrumpido por reinicio del servidor"
                for st in job.get("steps") or []:
                    if st.get("status") == "running":
                        st["status"] = "error"
                        st["detail"] = "interrumpido por reinicio del servidor"
                        st["ended_at"] = now_iso()
                    elif st.get("status") == "pending":
                        st["detail"] = "no ejecutado"
                job["updated_at"] = now_iso()
                try:
                    self._save_locked(job)
                except Exception:
                    pass
            self._jobs[job["id"]] = job

    def _save_locked(self, job: dict) -> None:
        path = self._job_path(job["id"])
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(job, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
        self._cond.notify_all()

    def _copy(self, job: dict) -> dict:
        return json.loads(json.dumps(job))

    def _summary(self, job: dict) -> dict:
        keys = ("id", "url", "langs", "status", "created_at", "updated_at", "video_id", "error", "review")
        return {k: self._copy(job.get(k)) for k in keys}

    # ---------- public API ----------
    def active_count(self) -> int:
        with self._lock:
            return sum(1 for j in self._jobs.values() if j.get("status") in ACTIVE)

    def exists(self, job_id: str) -> bool:
        with self._lock:
            return job_id in self._jobs

    def list_jobs(self, limit: int = 20) -> list[dict]:
        with self._lock:
            jobs = sorted(self._jobs.values(), key=lambda j: str(j.get("created_at") or ""), reverse=True)
            return [self._summary(j) for j in jobs[:limit]]

    def snapshot(self, job_id: str) -> dict | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return self._copy(job) if job else None

    def create(self, url: str, langs: list[str]) -> dict:
        with self._lock:
            if self.active_count() >= MAX_ACTIVE:
                raise CapacityError("ya hay 3 trabajos activos; espera a que termine uno")
            job_id = uuid.uuid4().hex[:12]
            stamp = now_iso()
            job = {
                "id": job_id,
                "url": url,
                "langs": list(langs),
                "status": "queued",
                "created_at": stamp,
                "updated_at": stamp,
                "video_id": None,
                "steps": [
                    {"key": k, "label": label, "status": "pending", "detail": "", "started_at": None, "ended_at": None}
                    for k, label in STEP_DEFS
                ],
                "log": "",
                "prompt": "",
                "context": "",
                "review": None,
                "error": None,
            }
            self._jobs[job_id] = job
            self._save_locked(job)
            snap = self._copy(job)
            self._broadcast_locked(job_id)
        self._pool.submit(self._run, job_id)
        return snap

    def wait_for(self, job_id: str, timeout: float = 30.0) -> dict | None:
        """Block until a job reaches a terminal state or timeout (used by tests)."""
        deadline = time.monotonic() + timeout
        with self._cond:
            while True:
                job = self._jobs.get(job_id)
                if not job or job.get("status") in TERMINAL:
                    return self._copy(job) if job else None
                left = deadline - time.monotonic()
                if left <= 0:
                    return self._copy(job)
                self._cond.wait(min(left, 0.5))

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)

    # ---------- subscriptions ----------
    def subscribe(self, job_id: str, q) -> None:
        with self._lock:
            self._subs.setdefault(job_id, []).append(q)

    def unsubscribe(self, job_id: str, q) -> None:
        with self._lock:
            subs = self._subs.get(job_id) or []
            if q in subs:
                subs.remove(q)
            if not subs:
                self._subs.pop(job_id, None)

    def _broadcast_locked(self, job_id: str) -> None:
        subs = self._subs.get(job_id) or []
        if not subs:
            return
        job = self._jobs.get(job_id)
        if not job:
            return
        snap = self._copy(job)
        for q in list(subs):
            try:
                q.put_nowait(snap)
            except Exception:
                pass

    # ---------- worker ----------
    def _update(self, job_id: str, fn) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            fn(job)
            job["updated_at"] = now_iso()
            self._save_locked(job)
            self._broadcast_locked(job_id)

    def _step_obj(self, job: dict, key: str) -> dict:
        for st in job["steps"]:
            if st["key"] == key:
                return st
        raise KeyError(key)

    def _start_step(self, job_id: str, key: str, detail: str = "") -> None:
        def fn(job):
            st = self._step_obj(job, key)
            st["status"] = "running"
            st["started_at"] = now_iso()
            if detail:
                st["detail"] = detail

        self._update(job_id, fn)

    def _finish_step(self, job_id: str, key: str, status: str, detail: str) -> None:
        def fn(job):
            st = self._step_obj(job, key)
            st["status"] = status
            st["detail"] = detail
            st["ended_at"] = now_iso()

        self._update(job_id, fn)

    def _append_log(self, job_id: str, text: str) -> None:
        if not text.strip():
            return

        def fn(job):
            job["log"] = _tail((job.get("log") or "") + "\n" + text)

        self._update(job_id, fn)

    def _fail(self, job_id: str, key: str | None, message: str) -> None:
        message = (message or "error desconocido").strip()[:500]

        def fn(job):
            job["status"] = "error"
            job["error"] = message
            if key:
                st = self._step_obj(job, key)
                if st["status"] != "error":
                    st["status"] = "error"
                    st["detail"] = message
                    st["ended_at"] = now_iso()
            for other in job["steps"]:
                if other["status"] == "pending":
                    other["detail"] = other["detail"] or "no ejecutado"

        self._update(job_id, fn)

    def _run_step(self, job_id: str, key: str, fn):
        """Run one step with captured stdout. Returns (ok, value_or_error)."""
        self._start_step(job_id, key)
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                value = fn()
        except Exception as e:  # noqa: BLE001 - report any step failure to the UI
            self._append_log(job_id, buf.getvalue())
            return False, f"{type(e).__name__}: {e}"
        self._append_log(job_id, buf.getvalue())
        return True, value

    def _run(self, job_id: str) -> None:
        job = self.snapshot(job_id)
        if not job:
            return
        url = job["url"]
        langs = list(job.get("langs") or [])
        try:
            self._update(job_id, lambda j: j.__setitem__("status", "running"))
            state: dict = {}

            # probe
            def do_probe():
                import yt_dlp

                with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noplaylist": True}) as ydl:
                    info = ydl.extract_info(url, download=False)
                vid = str(info["id"])
                state["vid"] = vid
                state["outdir"] = self.extracts / vid
                return vid

            ok, val = self._run_step(job_id, "probe", do_probe)
            if not ok:
                return self._fail(job_id, "probe", str(val))
            vid = str(val)
            outdir: Path = state["outdir"]

            def after_probe(j):
                j["video_id"] = vid
                self._step_obj(j, "probe")["status"] = "done"
                self._step_obj(j, "probe")["detail"] = f"id {vid}"
                self._step_obj(j, "probe")["ended_at"] = now_iso()

            self._update(job_id, after_probe)

            # download
            def do_download():
                import extract

                return extract.download(url, outdir, None)

            ok, val = self._run_step(job_id, "download", do_download)
            if not ok:
                return self._fail(job_id, "download", str(val))
            info = val
            self._finish_step(job_id, "download", "done", f"{(info.get('title') or vid)[:80]}")

            # captions
            def do_captions():
                import extract

                extract.fetch_captions(url, outdir, info, None)
                caps = sorted(p.name for p in (outdir / "captions").glob("video*.srt")) if (outdir / "captions").exists() else []
                return ", ".join(caps) if caps else "sin subtítulos de plataforma"

            ok, val = self._run_step(job_id, "captions", do_captions)
            if not ok:
                return self._fail(job_id, "captions", str(val))
            self._finish_step(job_id, "captions", "done", str(val))

            # transcribe + frames + report + template
            def do_transcribe():
                import extract

                extract.build_report(url, outdir, info, extract=True)
                meta = json.loads((outdir / "meta.json").read_text(encoding="utf-8"))
                return f"{meta.get('language') or 'idioma ?'} · {meta.get('frames', {}).get('count', 0)} fotogramas"

            ok, val = self._run_step(job_id, "transcribe_frames", do_transcribe)
            if not ok:
                return self._fail(job_id, "transcribe_frames", str(val))
            self._finish_step(job_id, "transcribe_frames", "done", str(val))

            # sources: review + prompt for the agent
            def do_sources():
                import context

                review = context.review_folder(outdir)
                md = context.sources_to_markdown(outdir, review, None)
                header = (
                    "Eres un agente de shortextract. Copia este mensaje en Freebuff (o en el agente que uses) "
                    "para escribir el estudio del video; no hace falta lanzar nada desde la web.\n\n"
                )
                text = (outdir / "analysis.md").read_text(encoding="utf-8", errors="replace") if (outdir / "analysis.md").exists() else ""
                return md, header + md, analysis_complete(text), text

            ok, val = self._run_step(job_id, "sources", do_sources)
            if not ok:
                return self._fail(job_id, "sources", str(val))
            md, prompt, already, baseline = val

            def after_sources(j):
                j["prompt"] = prompt
                j["context"] = f"/extracts/{vid}/context.md"
                self._step_obj(j, "sources")["status"] = "done"
                self._step_obj(j, "sources")["detail"] = "prompt listo para copiar"
                self._step_obj(j, "sources")["ended_at"] = now_iso()

            self._update(job_id, after_sources)

            # wait for analysis.md (or skip if the study already exists)
            if already:
                self._start_step(job_id, "wait_analysis", "ya existía un análisis completo")
                self._finish_step(job_id, "wait_analysis", "done", "ya existía un análisis completo")
            else:
                self._start_step(job_id, "wait_analysis", "esperando extracts/%s/analysis.md" % vid)
                self._update(job_id, lambda j: j.__setitem__("status", "awaiting_analysis"))
                deadline = time.monotonic() + self.analysis_timeout
                ready = False
                while time.monotonic() < deadline:
                    path = outdir / "analysis.md"
                    try:
                        current = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
                    except Exception:
                        current = ""
                    if current != baseline and analysis_complete(current):
                        ready = True
                        break
                    time.sleep(POLL_SECONDS)
                if not ready:
                    return self._fail(job_id, "wait_analysis", "tiempo de espera agotado: no se escribió analysis.md")
                self._finish_step(job_id, "wait_analysis", "done", "analysis.md escrito")
                self._update(job_id, lambda j: j.__setitem__("status", "running"))

            # translate (after the study exists, so translations are not stale)
            def do_translate():
                if not langs:
                    return "sin traducción pedida"
                import context

                meta = json.loads((outdir / "meta.json").read_text(encoding="utf-8"))
                src = str(meta.get("language") or "").lower()
                targets = [c for c in langs if c != src]
                if not targets:
                    return "el video ya está en el idioma pedido"
                context.translate_folder(outdir, targets, "es", "google", False)
                done = sorted(p.name for p in (outdir / "translations").iterdir() if p.is_dir()) if (outdir / "translations").exists() else []
                return "traducciones: " + (", ".join(done) if done else "ninguna")

            ok, val = self._run_step(job_id, "translate", do_translate)
            if not ok:
                return self._fail(job_id, "translate", str(val))
            self._finish_step(job_id, "translate", "done", str(val))

            # finalize: rebuild report, dashboard data, context pack
            def do_finalize():
                import context
                import extract

                extract.rebuild(outdir)
                if not context.build_dashboard():
                    raise RuntimeError("dashboard/build.py falló")
                review = context.review_folder(outdir)
                pack = context.build_pack(outdir, review, None)
                text = context.pack_to_markdown(pack)
                (outdir / "context.md").write_text(text, encoding="utf-8")
                return "context.md y dashboard actualizados"

            ok, val = self._run_step(job_id, "finalize", do_finalize)
            if not ok:
                return self._fail(job_id, "finalize", str(val))
            self._finish_step(job_id, "finalize", "done", str(val))

            # review
            def do_review():
                import context

                return context.review_folder(outdir)

            ok, val = self._run_step(job_id, "review", do_review)
            if not ok:
                return self._fail(job_id, "review", str(val))
            review = val if isinstance(val, dict) else {"ok": False, "errors": ["revisión sin resultado"], "warnings": []}
            errors = list(review.get("errors") or [])
            warnings = list(review.get("warnings") or [])
            summary = {"ok": bool(review.get("ok")), "errors": errors, "warnings": warnings}

            def finish(j):
                j["review"] = summary
                st = self._step_obj(j, "review")
                st["ended_at"] = now_iso()
                if summary["ok"]:
                    st["status"] = "done"
                    st["detail"] = f"sin errores · {len(warnings)} avisos"
                    j["status"] = "done"
                else:
                    st["status"] = "error"
                    st["detail"] = "; ".join(errors)[:300]
                    j["status"] = "error"
                    j["error"] = ("Revisión con errores: " + "; ".join(errors))[:500]

            self._update(job_id, finish)
        except Exception as e:  # noqa: BLE001 - never leave a job stuck in running
            self._fail(job_id, None, f"{type(e).__name__}: {e}")
        finally:
            with self._lock:
                job = self._jobs.get(job_id)
                if job and job.get("status") not in TERMINAL:
                    job["status"] = "error"
                    job["error"] = job.get("error") or "trabajo terminado sin estado final"
                    job["updated_at"] = now_iso()
                    try:
                        self._save_locked(job)
                    except Exception:
                        pass
                self._broadcast_locked(job_id)
