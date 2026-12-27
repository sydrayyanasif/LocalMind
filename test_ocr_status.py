import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageDraw
from reportlab.pdfgen.canvas import Canvas
import reader
import studio


class OCRStatusTests(unittest.TestCase):
    def test_scanned_pdf_is_rendered_and_labeled(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            image = Image.new("RGB", (600, 160), "white")
            ImageDraw.Draw(image).text((20, 50), "TEST OCR DOCUMENT", fill="black")
            png = folder / "scan.png"
            image.save(png)
            pdf = folder / "scan.pdf"
            canvas = Canvas(str(pdf))
            canvas.drawImage(str(png), 30, 500)
            canvas.save()
            with patch.object(reader, "ocr_command", return_value=None):
                with self.assertRaises(reader.OCRRequired):
                    list(reader.extract(pdf))
            def fake_ocr(command, **kwargs):
                self.assertTrue(Path(command[1]).read_bytes().startswith(b"\x89PNG"))
                return SimpleNamespace(stdout=b"TEST OCR DOCUMENT")
            with patch.object(reader, "ocr_command", return_value="tesseract"), patch.object(reader.subprocess, "run", side_effect=fake_ocr):
                self.assertEqual(list(reader.extract(pdf)), [("page 1 (OCR)", "TEST OCR DOCUMENT")])

    def test_status_reports_missing_services(self):
        with patch.object(studio, "urlopen", side_effect=OSError), patch("reader.ocr_command", return_value=None), patch.object(studio, "vector_index", None):
            status = studio.system_status()
        self.assertFalse(status["ollama"])
        self.assertFalse(status["answer_ready"])
        self.assertFalse(status["vector_ready"])
        self.assertFalse(status["ocr_ready"])

    def test_semantic_history_recovers_different_wording(self):
        from array import array
        history = [dict(q="We call the project Tamarind", answer="ok")]
        history.extend(dict(q=f"unrelated {i}", answer="ok") for i in range(12))
        def embeddings(texts):
            return [array("f", [1, 0])] + [array("f", [1, 0]) if "Tamarind" in t else array("f", [0, 1]) for t in texts[1:]]
        with patch.object(studio, "vectors", side_effect=embeddings):
            result = studio.relevant_history("What label did we mention earlier?", history)
        self.assertIn("Tamarind", result[0]["q"])
