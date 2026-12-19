import json
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import app


class RetrievalTests(unittest.TestCase):
    @staticmethod
    def index_sections(name, sections):
        reader = SimpleNamespace(returncode=0, stdout=json.dumps(sections))
        with patch.object(app.Path, "stat", return_value=SimpleNamespace(st_size=10)), \
             patch.object(app.Path, "resolve", return_value=app.Path(name)), \
             patch.object(app.subprocess, "run", return_value=reader):
            rows, notes = app.index([name])
        if not rows:
            raise AssertionError(notes)
        return rows

    def test_sheet_title_disambiguates_six_identical_city_rows(self):
        sections = [(f"{year} row 2", f"City: Delhi | Revenue: {year - 2000}")
                    for year in range(2024, 2030)]
        rows = self.index_sections("Sales.XLSX", sections)
        hits = app.search("What is the revenue for Delhi in 2024?", rows)
        self.assertEqual(hits[0][0], "Sales.XLSX / 2024 row 2")
        self.assertNotIn("2", rows[0][2])

    def test_preposition_is_not_evidence(self):
        rows = self.index_sections("Sales.xlsx", [("Sales row 2", "City: Chennai | Branch: in India")])
        self.assertEqual(app.search("What is the tax rate in Delhi?", rows), [])

    def test_answer_is_inside_prompt(self):
        text = "information " * 95 + "Zenith 9999"
        rows = self.index_sections("Plan.docx", [("body", text)])
        hits = app.search("What is the Zenith target?", rows)
        self.assertIn("Zenith 9999", hits[0][1][:900])
        self.assertTrue(all(len(body) <= 850 for _, body, _ in rows))

    def test_overlapping_words(self):
        text = " ".join(f"word{i:04}" for i in range(400))
        chunks = list(app.passages(text))
        self.assertTrue(all(len(c) <= 850 for c in chunks))
        self.assertEqual(set(" ".join(chunks).split()), set(text.split()))
        for previous, current in zip(chunks, chunks[1:]):
            self.assertTrue(set(previous.split()) & set(current.split()))

    def test_unbroken_text_has_no_gaps(self):
        text = "x" * 840 + "Needle" * 7 + "x" * 5000 + "end"
        chunks = list(app.passages(text))
        self.assertTrue(all(len(c) <= 850 for c in chunks))
        self.assertTrue(any("Needle" * 7 in c for c in chunks))
        self.assertTrue(chunks[-1].endswith("end"))
        self.assertEqual(list(app.passages(" \t\n ")), [])


if __name__ == "__main__":
    unittest.main()
