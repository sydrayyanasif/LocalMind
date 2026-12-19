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
