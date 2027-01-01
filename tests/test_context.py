import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import context  # noqa: E402

SECTIONS = [
    "Resumen",
    "Transcripción limpia",
    "Qué se ve en pantalla",
    "Datos y recursos extraídos",
    "Estructura y técnicas",
    "Puntos fuertes y débiles",
    "Conclusiones y acciones",
]


def make_analysis(title="Video de prueba", pending=False):
    lines = [f"# {title}", "", "- Estado: pendiente" if pending else "- Estado: completo", ""]
    for name in SECTIONS:
        lines.append(f"## {name}")
        lines.append("")
        lines.append("_(pendiente de escribir)_" if pending else f"Contenido suficiente de la sección {name.lower()} para la revisión automática.")
        lines.append("")
    return "\n".join(lines)


def make_folder(root: Path, vid="vid1", analysis=None, frames=True, transcript=True):
    vd = root / vid
    (vd / "frames").mkdir(parents=True)
    (vd / "captions").mkdir()
    (vd / "transcript").mkdir()
    (vd / "media").mkdir()
    meta = {
        "id": vid,
        "platform": "YouTube",
        "title": "Video de prueba",
        "url": "https://example.com/v/1",
        "duration_s": 12.5,
        "stats": {"views": 100, "likes": 5, "comments": 1},
    }
    (vd / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (vd / "report.md").write_text("# report\n", encoding="utf-8")
    if frames:
        (vd / "frames" / "f_001.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        (vd / "frames" / "contact_01.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    if transcript:
        segs = {"segments": [{"start": 0.0, "end": 1.5, "text": "hola mundo"}], "language": "es"}
        (vd / "transcript" / "transcript.json").write_text(json.dumps(segs), encoding="utf-8")
    (vd / "analysis.md").write_text(analysis if analysis is not None else make_analysis(), encoding="utf-8")
    return vd


class ParseTest(unittest.TestCase):
    def test_parse_md_title_and_sections(self):
        title, sections = context._parse_md(make_analysis("Mi título"))
        self.assertEqual(title, "Mi título")
        self.assertEqual(len(sections), 7)
        self.assertIn("resumen", sections)
        self.assertIn("que se ve en pantalla", sections)


class CheckAnalysisTest(unittest.TestCase):
    def test_valid_original_passes(self):
        checks = context._check_analysis(make_analysis(), "analysis.md")
        self.assertEqual([c for c in checks if c[0] == "error"], [])

    def test_pending_template_fails(self):
        checks = context._check_analysis(make_analysis(pending=True), "analysis.md")
        self.assertTrue(any(c[1] == "pending" for c in checks if c[0] == "error"))

    def test_missing_section_fails(self):
        text = make_analysis().replace("## Conclusiones y acciones", "## Otra cosa")
        checks = context._check_analysis(text, "analysis.md")
        self.assertTrue(any(c[1] == "sections" for c in checks if c[0] == "error"))

    def test_empty_section_fails(self):
        text = make_analysis().replace("Contenido suficiente de la sección resumen para la revisión automática.", "x")
        checks = context._check_analysis(text, "analysis.md")
        self.assertTrue(any(c[1] == "sections-empty" for c in checks if c[0] == "error"))

    def test_translated_accepts_other_titles(self):
        lines = ["# Estudio", "", "- État : complet", ""]
        for i in range(7):
            lines += [f"## Section {i}", "", "Assez de contenu pour cette section traduite du etude."]
            lines.append("")
        checks = context._check_analysis("\n".join(lines), "translations/fr/analysis.md", translated=True)
        self.assertEqual([c for c in checks if c[0] == "error"], [])


class ReviewFolderTest(unittest.TestCase):
    def test_ready_folder_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            vd = make_folder(Path(tmp))
            review = context.review_folder(vd)
            self.assertTrue(review["ok"], review["errors"])
            self.assertEqual(review["errors"], [])
            self.assertEqual(review["status"], "ready")

    def test_missing_frames_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            vd = make_folder(Path(tmp), frames=False)
            review = context.review_folder(vd)
            self.assertFalse(review["ok"])
            self.assertTrue(any("fotogramas" in e for e in review["errors"]))

    def test_missing_transcript_is_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            vd = make_folder(Path(tmp), transcript=False)
            review = context.review_folder(vd)
            self.assertTrue(review["ok"], review["errors"])
            self.assertTrue(any("transcripción" in w or "subtítulos" in w for w in review["warnings"]))

    def test_missing_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            review = context.review_folder(Path(tmp) / "nope")
            self.assertFalse(review["ok"])


class PackTest(unittest.TestCase):
    def test_pack_contains_sections_and_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            vd = make_folder(Path(tmp))
            (vd / "notes.md").write_text("# Notas\n\n- Revisado: sí\n", encoding="utf-8")
            review = context.review_folder(vd)
            pack = context.build_pack(vd, review, None)
            self.assertEqual(pack["user_notes"].strip(), "# Notas\n\n- Revisado: sí")
            md = context.pack_to_markdown(pack)
            self.assertIn("## Revisión", md)
            self.assertIn("## Estudio", md)
            self.assertIn("Transcripción con marcas de tiempo", md)
            self.assertIn("Notas y revisión del usuario", md)
            self.assertIn("hola mundo", md)


if __name__ == "__main__":
    unittest.main()
