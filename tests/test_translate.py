import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import translate  # noqa: E402


class FixSpacingTest(unittest.TestCase):
    def test_repairs_glued_markers(self):
        self.assertEqual(translate._fix_md_spacing("##Resumen"), "## Resumen")
        self.assertEqual(translate._fix_md_spacing("-punto"), "- punto")
        self.assertEqual(translate._fix_md_spacing("1.uno"), "1. uno")

    def test_keeps_valid_markdown(self):
        for line in ("## Resumen", "- punto", "1. uno", "**negrita**", "1.5 metros", "- [x] tarea"):
            self.assertEqual(translate._fix_md_spacing(line), line)


class ProtectTest(unittest.TestCase):
    def test_protect_and_restore(self):
        text = "Mira `codigo` en https://example.com/a y 0:07 luego"
        protected, saved = translate.protect(text)
        self.assertNotIn("codigo", protected)
        self.assertNotIn("https://example.com", protected)
        self.assertNotIn("0:07", protected)
        self.assertEqual(translate.restore(protected, saved), text)


class TranslateMarkdownTest(unittest.TestCase):
    def test_structure_survives_fake_translator(self):
        md = "# Titulo\n\nTexto normal.\n\n- item uno\n- item dos\n\n```\ncode block\n```"
        calls = []

        def fake_raw(text, sl, tl, provider="google"):
            calls.append(text)
            return "\n".join(line.upper() for line in text.split("\n"))

        with mock.patch.object(translate, "translate_raw", side_effect=fake_raw):
            out = translate.translate_markdown(md, "es", "en")
        lines = out.split("\n")
        self.assertEqual(lines[0], "# TITULO")
        self.assertEqual(lines[2], "TEXTO NORMAL.")
        self.assertEqual(lines[4], "- ITEM UNO")
        self.assertEqual(lines[7], "```")
        self.assertEqual(lines[8], "code block")
        self.assertTrue(any("Titulo" in c for c in calls))

    def test_line_mapping_fallback(self):
        md = "uno\ndos"

        def fake_raw(text, sl, tl, provider="google"):
            if "\n" in text:
                return "una sola linea"
            return text.upper()

        with mock.patch.object(translate, "translate_raw", side_effect=fake_raw):
            out = translate.translate_markdown(md, "es", "en")
        self.assertEqual(out, "UNO\nDOS")

    def test_placeholders_restored(self):
        md = "Usa `pip install` ahora"

        def fake_raw(text, sl, tl, provider="google"):
            return text.replace("Usa", "Use").replace("ahora", "now")

        with mock.patch.object(translate, "translate_raw", side_effect=fake_raw):
            out = translate.translate_markdown(md, "es", "en")
        self.assertIn("`pip install`", out)
        self.assertTrue(out.startswith("Use"))


class SegmentsTest(unittest.TestCase):
    def test_segments_keep_times_and_count(self):
        segs = [
            {"start": 0.0, "end": 1.0, "text": "uno"},
            {"start": 1.0, "end": 2.0, "text": "dos"},
            {"start": 2.0, "end": 3.0, "text": "tres"},
        ]

        def fake_raw(text, sl, tl, provider="google"):
            return "\n".join(line.upper() for line in text.split("\n"))

        with mock.patch.object(translate, "translate_raw", side_effect=fake_raw):
            out = translate.translate_segments(segs, "es", "en")
        self.assertEqual(len(out), 3)
        self.assertEqual([s["start"] for s in out], [0.0, 1.0, 2.0])
        self.assertEqual([s["end"] for s in out], [1.0, 2.0, 3.0])
        self.assertEqual([s["text"] for s in out], ["UNO", "DOS", "TRES"])


if __name__ == "__main__":
    unittest.main()
