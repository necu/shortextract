import http.client
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
DASH = ROOT / "dashboard"
for p in (str(ROOT), str(DASH)):
    if p not in sys.path:
        sys.path.insert(0, p)

import jobs  # noqa: E402
import serve  # noqa: E402


class SanitizeStateTest(unittest.TestCase):
    def test_drops_unknown_keys_and_bad_ids(self):
        raw = {
            "prefs": {"contentLang": "fr", "bad": {"nested": 1}},
            "notes": {"good_id": [{"text": "hola"}], "../evil": ["x"], "other": "no-list"},
            "checks": {"good_id": ["paso", 5]},
            "watched": {"good_id": 1, "../x": True},
            "columns": ["title", 3],
            "extra": "ignored",
        }
        out = serve.sanitize_state(raw)
        self.assertNotIn("extra", out)
        self.assertEqual(out["prefs"], {"contentLang": "fr"})
        self.assertNotIn("../evil", out["notes"])
        self.assertEqual(out["notes"]["good_id"], [{"text": "hola"}])
        self.assertNotIn("other", out["notes"])
        self.assertEqual(out["checks"]["good_id"], ["paso"])
        self.assertEqual(out["watched"]["good_id"], True)
        self.assertNotIn("../x", out["watched"])
        self.assertEqual(out["columns"], ["title"])

    def test_rejects_non_object(self):
        with self.assertRaises(ValueError):
            serve.sanitize_state([1, 2, 3])


class StateExportTest(unittest.TestCase):
    def test_write_state_and_export_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            extracts = tmp / "extracts"
            vd = extracts / "vid1"
            vd.mkdir(parents=True)
            (vd / "meta.json").write_text(json.dumps({"id": "vid1", "title": "Uno"}), encoding="utf-8")
            state_file = tmp / "data" / "state.json"
            state = {
                "prefs": {"contentLang": "en"},
                "notes": {"vid1": [{"date": "2027-01-01", "text": "nota de prueba"}]},
                "checks": {"vid1": ["ver gancho"]},
                "watched": {"vid1": True},
            }
            with mock.patch.object(serve, "STATE_FILE", state_file), mock.patch.object(serve, "EXTRACTS", extracts):
                written = serve.write_state(serve.sanitize_state(state))
                self.assertTrue(state_file.exists())
                notes = vd / "notes.md"
                self.assertTrue(notes.exists())
                text = notes.read_text(encoding="utf-8")
                self.assertIn("Revisado: sí", text)
                self.assertIn("- [x] ver gancho", text)
                self.assertIn("nota de prueba", text)
                self.assertEqual(len(written), 1)

                # Empty state removes notes.md again.
                serve.write_state(serve.sanitize_state({"prefs": {}, "notes": {}, "checks": {}, "watched": {}}))
                self.assertFalse(notes.exists())


class SearchTest(unittest.TestCase):
    def test_search_ignores_case_and_accents(self):
        data = {
            "videos": [
                {
                    "id": "a",
                    "title": "Cómo funciona Whisper",
                    "summary": "Resumen sobre herramientas",
                    "sections": [{"raw": "## Transcripción limpia\n\nTexto del estudio sobre edición."}],
                    "transcript": [{"text": "hablamos de zapatillas y edición"}],
                    "captions": {"cues": []},
                    "upload_date": "20260101",
                },
                {
                    "id": "b",
                    "title": "Otro video",
                    "summary": "Nada que ver",
                    "sections": [],
                    "transcript": [{"text": "solo música"}],
                    "captions": {"cues": []},
                    "upload_date": "20260102",
                },
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "data.json"
            p.write_text(json.dumps(data), encoding="utf-8")
            with mock.patch.object(serve, "PUBLIC_DATA", p), mock.patch.dict(serve._search_cache, {"mtime": None, "docs": None}):
                total, results = serve.search_videos("transcripcion")
                self.assertEqual(total, 1)
                self.assertEqual(results[0]["id"], "a")
                self.assertTrue(any(f["name"] == "estudio" for f in results[0]["fields"]))
                total, results = serve.search_videos("ZAPATILLAS")
                self.assertEqual(total, 1)
                self.assertTrue(any(f["name"] == "transcripción" for f in results[0]["fields"]))
                total, results = serve.search_videos("whisper zapatillas")
                self.assertEqual(total, 1)
                total, results = serve.search_videos("a+b (c)")
                self.assertEqual(total, 0)
                with self.assertRaises(FileNotFoundError):
                    with mock.patch.object(serve, "PUBLIC_DATA", Path(tmp) / "missing.json"):
                        serve.search_videos("hola")


class HttpTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        dist = root / "dist"
        dist.mkdir()
        (dist / "index.html").write_text("<!doctype html><title>t</title>", encoding="utf-8")
        extracts = root / "extracts"
        media = extracts / "vid1" / "media"
        media.mkdir(parents=True)
        (extracts / "vid1" / "meta.json").write_text(json.dumps({"id": "vid1"}), encoding="utf-8")
        (media / "video.mp4").write_bytes(bytes(range(256)) * 2)
        state_file = root / "data" / "state.json"
        jobs_dir = root / "data" / "jobs"
        self.patches = [
            mock.patch.object(serve, "DIST", dist),
            mock.patch.object(serve, "EXTRACTS", extracts),
            mock.patch.object(serve, "STATE_FILE", state_file),
            mock.patch.object(serve, "MANAGER", jobs.JobManager(jobs_dir=jobs_dir, extracts=extracts, max_workers=1)),
        ]
        for p in self.patches:
            p.start()
        self.server = serve.http.server.ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        if serve.MANAGER is not None:
            serve.MANAGER.shutdown()
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        hdrs = dict(headers or {})
        payload = None
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        conn.request(method, path, body=payload, headers=hdrs)
        res = conn.getresponse()
        data = res.read()
        out = (res.status, {k.lower(): v for k, v in res.getheaders()}, data)
        conn.close()
        return out

    def test_index_headers_and_range(self):
        status, headers, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("content-type", ""))
        self.assertEqual(headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(headers.get("referrer-policy"), "no-referrer")
        self.assertIn("default-src 'self'", headers.get("content-security-policy", ""))
        self.assertEqual(headers.get("accept-ranges"), "bytes")

        status, headers, body = self.request("GET", "/extracts/vid1/media/video.mp4", headers={"Range": "bytes=0-99"})
        self.assertEqual(status, 206)
        self.assertEqual(len(body), 100)
        self.assertEqual(headers.get("content-range"), "bytes 0-99/512")
        self.assertIn("content-security-policy", headers)

    def test_health_and_methods(self):
        status, _, body = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertTrue(data["ok"])
        self.assertEqual(data["extracts"], 1)
        self.assertIn("jobs_active", data)

        status, headers, body = self.request("PUT", "/api/state", body={"prefs": {}})
        self.assertEqual(status, 405)
        self.assertIn("application/json", headers.get("content-type", ""))
        self.assertEqual(json.loads(body)["ok"], False)

        status, _, body = self.request("GET", "/api/nope")
        self.assertEqual(status, 404)
        self.assertEqual(json.loads(body)["ok"], False)

    def test_state_roundtrip(self):
        status, _, body = self.request("POST", "/api/state", body={"prefs": {"contentLang": "fr"}, "notes": {}, "checks": {}, "watched": {}})
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["ok"])
        status, _, body = self.request("GET", "/api/state")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["prefs"]["contentLang"], "fr")

    def test_analyze_validation(self):
        for bad in ({}, {"url": "ftp://x"}, {"url": "https://x.com/v", "langs": ["espa"]}, {"url": "https://x.com/v", "langs": ["en", "fr", "pt", "de", "it", "es", "nl"]}):
            status, _, body = self.request("POST", "/api/analyze", body=bad)
            self.assertEqual(status, 400, bad)
            self.assertFalse(json.loads(body)["ok"])

    def test_search_requires_query(self):
        status, _, body = self.request("GET", "/api/search?q=a")
        self.assertEqual(status, 400)
        self.assertFalse(json.loads(body)["ok"])


if __name__ == "__main__":
    unittest.main()
