import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
DASH = ROOT / "dashboard"
for p in (str(ROOT), str(DASH)):
    if p not in sys.path:
        sys.path.insert(0, p)

import jobs  # noqa: E402


class ValidationTest(unittest.TestCase):
    def test_accepts_valid_request(self):
        url, langs = jobs.validate_request({"url": " https://example.com/reel/1 ", "langs": ["EN", "fr", "en"]})
        self.assertEqual(url, "https://example.com/reel/1")
        self.assertEqual(langs, ["en", "fr"])

    def test_accepts_missing_langs(self):
        url, langs = jobs.validate_request({"url": "http://example.com/v"})
        self.assertEqual(langs, [])

    def test_rejects_bad_input(self):
        bad = [
            "no-dict",
            {},
            {"url": ""},
            {"url": "ftp://example.com/v"},
            {"url": "https://example.com/" + "a" * 2100},
            {"url": "https://example.com/v", "langs": "en"},
            {"url": "https://example.com/v", "langs": ["english"]},
            {"url": "https://example.com/v", "langs": ["en", "fr", "pt", "de", "it", "es", "nl"]},
        ]
        for item in bad:
            with self.assertRaises(jobs.ValidationError, msg=str(item)):
                jobs.validate_request(item)

    def test_analysis_complete(self):
        self.assertFalse(jobs.analysis_complete(""))
        self.assertFalse(jobs.analysis_complete("# T\n\n_(pendiente de escribir)_"))
        self.assertTrue(jobs.analysis_complete("# T\n\n## Resumen\n\ntexto"))


class PersistenceTest(unittest.TestCase):
    def test_stale_jobs_are_marked_interrupted(self):
        with tempfile.TemporaryDirectory() as tmp:
            jd = Path(tmp)
            stale = {
                "id": "aaaaaaaaaaaa",
                "url": "https://example.com/v",
                "langs": [],
                "status": "running",
                "created_at": "2027-01-01T00:00:00Z",
                "updated_at": "2027-01-01T00:00:00Z",
                "video_id": None,
                "steps": [{"key": "probe", "label": "x", "status": "running", "detail": "", "started_at": None, "ended_at": None}],
                "log": "",
                "prompt": "",
                "context": "",
                "review": None,
                "error": None,
            }
            (jd / "aaaaaaaaaaaa.json").write_text(json.dumps(stale), encoding="utf-8")
            done = dict(stale, id="bbbbbbbbbbbb", status="done")
            (jd / "bbbbbbbbbbbb.json").write_text(json.dumps(done), encoding="utf-8")
            (jd / "ignored.json").write_text("{}", encoding="utf-8")
            mgr = jobs.JobManager(jobs_dir=jd, extracts=jd / "extracts")
            try:
                snap = mgr.snapshot("aaaaaaaaaaaa")
                self.assertIsNotNone(snap)
                self.assertEqual(snap["status"], "error")
                self.assertIn("interrumpido", snap["error"])
                self.assertEqual(snap["steps"][0]["status"], "error")
                self.assertEqual(mgr.snapshot("bbbbbbbbbbbb")["status"], "done")
                self.assertEqual(len(mgr.list_jobs()), 2)
            finally:
                mgr.shutdown()

    def test_invalid_id_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            mgr = jobs.JobManager(jobs_dir=tmp, extracts=Path(tmp) / "e")
            try:
                with self.assertRaises(jobs.ValidationError):
                    mgr._job_path("../evil")
            finally:
                mgr.shutdown()


class FakeYDL:
    def __init__(self, opts=None):
        self.opts = opts or {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def extract_info(self, url, download=False):
        return {"id": "fakevid", "title": "Video falso", "uploader": "tester", "extractor_key": "Generic"}


class WorkerFlowTest(unittest.TestCase):
    def test_full_flow_waits_for_analysis_then_finishes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            extracts = root / "extracts"
            jobs_dir = root / "jobs"
            outdir = extracts / "fakevid"

            def fake_build_report(url, out, info, extract=True):
                out.mkdir(parents=True, exist_ok=True)
                (out / "meta.json").write_text(json.dumps({"id": "fakevid", "language": "es", "frames": {"count": 1}}), encoding="utf-8")
                (out / "analysis.md").write_text("# Video falso\n\n- Estado: pendiente\n\n## Resumen\n\n_(pendiente de escribir)_\n", encoding="utf-8")

            def fake_review(vd):
                return {"ok": True, "errors": [], "warnings": ["aviso de prueba"], "status": "ready"}

            mgr = jobs.JobManager(jobs_dir=jobs_dir, extracts=extracts, analysis_timeout=10, max_workers=1)
            try:
                with mock.patch.dict(sys.modules, {"yt_dlp": mock.Mock(YoutubeDL=FakeYDL)}), \
                        mock.patch("extract.download", return_value={"id": "fakevid", "title": "Video falso"}), \
                        mock.patch("extract.fetch_captions", return_value=None), \
                        mock.patch("extract.build_report", side_effect=fake_build_report), \
                        mock.patch("extract.rebuild", side_effect=lambda vd: (vd / "report.md").write_text("# report\n", encoding="utf-8")), \
                        mock.patch("context.review_folder", side_effect=fake_review), \
                        mock.patch("context.sources_to_markdown", return_value="## fuentes\n\nhola"), \
                        mock.patch("context.build_pack", return_value={"id": "fakevid"}), \
                        mock.patch("context.pack_to_markdown", return_value="# contexto\n"), \
                        mock.patch("context.build_dashboard", return_value=True), \
                        mock.patch("context.translate_folder", return_value=None), \
                        mock.patch.object(jobs, "POLL_SECONDS", 0.02):
                    # A subscriber must receive updates while the job advances.
                    q = __import__("queue").Queue()
                    received = []
                    snap = mgr.create("https://example.com/v", [])
                    mgr.subscribe(snap["id"], q)
                    # Wait until it is waiting for analysis.md.
                    deadline = time.monotonic() + 5
                    current = None
                    while time.monotonic() < deadline:
                        current = mgr.snapshot(snap["id"])
                        if current and current["status"] == "awaiting_analysis":
                            break
                        time.sleep(0.02)
                    self.assertEqual(current["status"], "awaiting_analysis")
                    self.assertEqual(current["video_id"], "fakevid")
                    self.assertIn("## fuentes", current["prompt"])
                    self.assertEqual(current["context"], "/extracts/fakevid/context.md")
                    # Agent writes the study.
                    (outdir / "analysis.md").write_text("# Video falso\n\n- Estado: completo\n\n## Resumen\n\nListo.\n", encoding="utf-8")
                    final = mgr.wait_for(snap["id"], timeout=5)
                    self.assertEqual(final["status"], "done", final.get("error"))
                    self.assertTrue(final["review"]["ok"])
                    self.assertEqual(final["review"]["warnings"], ["aviso de prueba"])
                    self.assertTrue((outdir / "context.md").exists())
                    while not q.empty():
                        received.append(q.get_nowait())
                    self.assertTrue(any(r["status"] == "awaiting_analysis" for r in received))
                # Persisted JSON matches final state.
                saved = json.loads((jobs_dir / f"{snap['id']}.json").read_text(encoding="utf-8"))
                self.assertEqual(saved["status"], "done")
                self.assertEqual([s["status"] for s in saved["steps"]], ["done"] * len(jobs.STEP_DEFS))
            finally:
                mgr.shutdown()

    def test_review_errors_end_in_error_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            extracts = root / "extracts"
            outdir = extracts / "fakevid"

            def fake_build_report(url, out, info, extract=True):
                out.mkdir(parents=True, exist_ok=True)
                (out / "meta.json").write_text(json.dumps({"id": "fakevid", "language": "es", "frames": {"count": 1}}), encoding="utf-8")
                (out / "analysis.md").write_text("# Video falso\n\n- Estado: completo\n\n## Resumen\n\nYa escrito.\n", encoding="utf-8")

            mgr = jobs.JobManager(jobs_dir=root / "jobs", extracts=extracts, analysis_timeout=2, max_workers=1)
            try:
                with mock.patch.dict(sys.modules, {"yt_dlp": mock.Mock(YoutubeDL=FakeYDL)}), \
                        mock.patch("extract.download", return_value={"id": "fakevid"}), \
                        mock.patch("extract.fetch_captions", return_value=None), \
                        mock.patch("extract.build_report", side_effect=fake_build_report), \
                        mock.patch("extract.rebuild", return_value=None), \
                        mock.patch("context.review_folder", return_value={"ok": False, "errors": ["falta análisis"], "warnings": []}), \
                        mock.patch("context.sources_to_markdown", return_value="## fuentes"), \
                        mock.patch("context.build_pack", return_value={}), \
                        mock.patch("context.pack_to_markdown", return_value="# contexto\n"), \
                        mock.patch("context.build_dashboard", return_value=True), \
                        mock.patch("context.translate_folder", return_value=None):
                    snap = mgr.create("https://example.com/v", ["en"])
                    final = mgr.wait_for(snap["id"], timeout=5)
                    self.assertEqual(final["status"], "error")
                    self.assertFalse(final["review"]["ok"])
                    self.assertIn("falta análisis", final["error"])
                    # "already complete" skips the wait step.
                    wait = [s for s in final["steps"] if s["key"] == "wait_analysis"][0]
                    self.assertEqual(wait["status"], "done")
                    self.assertIn("ya existía", wait["detail"])
            finally:
                mgr.shutdown()


if __name__ == "__main__":
    unittest.main()
