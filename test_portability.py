import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import reader


class PortabilityTests(unittest.TestCase):
    def test_active_python(self):
        self.assertEqual(app.PYTHON, sys.executable)

    def test_missing_reader_retries_project_python(self):
        from subprocess import CompletedProcess
        with patch.object(app, "PYTHON", "other-python"), \
             patch.object(app.Path, "is_file", return_value=True), \
             patch.object(app.subprocess, "run", side_effect=[
                 CompletedProcess([], reader.MISSING_LIBRARY), CompletedProcess([], 0)]) as run:
            self.assertEqual(app.run_reader(Path("sample.pdf")).returncode, 0)
            self.assertEqual(run.call_args.args[0][0], str(app.PROJECT_PYTHON))

    def test_setup_error_and_unreadable_file_are_distinct(self):
        from subprocess import CompletedProcess
        with patch.object(app.subprocess, "run", return_value=CompletedProcess([], 1)) as run:
            self.assertEqual(app.run_reader(Path("bad.pdf")).returncode, 1)
            run.assert_called_once()
        for ext, package in reader.PACKAGES.items():
            self.assertIn(package, app.reader_error(ext, reader.MISSING_LIBRARY))
        self.assertIn("password", app.reader_error(".pdf", reader.PASSWORD_REQUIRED))

    def test_locked_pdf(self):
        from pypdf import PdfWriter
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "locked.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=100, height=100)
            writer.encrypt("test-only")
            writer.write(path)
            self.assertEqual(app.run_reader(path).returncode, reader.PASSWORD_REQUIRED)

    @patch("reader.office_command", return_value="soffice")
    def test_legacy_conversion(self, _):
        from docx import Document

        def convert(args, **kwargs):
            self.assertEqual(args[0], "soffice")
            self.assertIn("--headless", args)
            self.assertIn("-env:UserInstallation=file:", args[1])
            self.assertEqual(args[args.index("--convert-to")+1], "docx")
            output = Path(args[args.index("--outdir")+1])
            document = Document()
            document.add_paragraph("Converted text")
            document.save(output / "Old file.docx")

        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "Old file.DOC"
            source.write_bytes(b"original")
            with patch("reader.subprocess.run", side_effect=convert):
                self.assertEqual(list(reader.extract(source)), [("body", "Converted text")])
            self.assertEqual(source.read_bytes(), b"original")
