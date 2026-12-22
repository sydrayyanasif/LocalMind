import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import conversation
import grounding
import studio
import tabular
from storage import Store


class ReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            ("log.xlsx / Work row 2", "Team: East | Actual: 21 | Target: 30", {}),
            ("log.xlsx / Work row 3", "Team: West | Actual: 72 | Target: 60", {}),
        ]

    def test_sheet_followup_and_scope(self):
        with patch.dict(studio.docs, {"log.xlsx": (self.rows, [])}), \
             patch("studio.ollama", side_effect=AssertionError):
            for mode in ["mind", "ask"]:
                history = []
                for q, expected in [("Did East reach its target?", "9 short"),
                                    ("And as a percentage?", "70%"),
                                    ("What about West?", "120%"),
                                    ("How do you know?", "Actual: 72")]:
                    d = dict(q=q, mode=mode, names=["log.xlsx"])
                    result = studio.assistant(d, history, [], None) if mode=="mind" else studio.query(d, history)
                    self.assertIn(expected, result["answer"])
                    self.assertEqual(len(result["hits"]), 1)
                    history.append(dict(d, **result))

    def test_bad_or_ambiguous_rows(self):
        self.assertIsNone(tabular.record("f.xlsx / A row 2", "Key: A | Target: 50 | Actual: $30"))
        self.assertIsNone(tabular.record("f.xlsx / A row 2", "Key: A | Target: 50 | Actual: 30 | Unit: USD"))
        duplicate = self.rows + [("log.xlsx / Work row 4", self.rows[0][1], {})]
        self.assertFalse(tabular.answer("East target?", duplicate, {})["hits"])
        zero = [("log.xlsx / Work row 2", "Team: East | Actual: 21 | Target: 0", {})]
        self.assertIn("zero", tabular.answer("East target percentage?", zero, {})["answer"])

    def test_cited_passages_only(self):
        hits = [row[:2] for row in self.rows]
        selection = grounding.resolve('{"status":"supported","ids":[2]}', "West?", hits)
        previous = dict(selection, hits=hits)
        self.assertEqual(conversation.previous_evidence(previous, self.rows), [hits[1]])
        previous.update(grounding.resolve("invalid [1]", "West?", hits))
        self.assertFalse(conversation.previous_evidence(previous, self.rows))

    def test_replacement_survives_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.db"
            store = Store(path)
            store.add("log.xlsx", self.rows, [])
            versions, history = store.context("chat", ["log.xlsx"])
            self.assertFalse(history)
            store.save("chat", dict(q="East target?", source_versions=versions))
            store = Store(path)
            store.load()
            self.assertTrue(store.context("chat", ["log.xlsx"])[1])
            store.remove("log.xlsx")
            store.add("log.xlsx", self.rows[1:], [])
            self.assertFalse(store.context("chat", ["log.xlsx"])[1])
            self.assertTrue(store.history("chat"))

    def test_highlights_cover_both_sources(self):
        hits = [("a.pdf / page 1", "A heading"), ("a.pdf / page 2", "A warranty lasts 18 months."),
                ("b.docx / body", "Repairs take two days.")]
        for compare in (True, False):
            result = grounding.digest(hits, compare)
            self.assertIn("18 months", result["answer"])
            self.assertIn("two days", result["answer"])
            self.assertEqual(set(result["evidence_ids"]), {1, 2, 3})

    def test_single_lookup_and_cited_context(self):
        first, second = self.rows
        data = dict(q="Explain that", mode="mind", names=["log.xlsx"])
        old = dict(data, q="Which team?", hits=[first[:2], second[:2]],
                   evidence_ids=[2], answer="West [2]")
        with patch.dict(studio.docs, {"log.xlsx": (self.rows, [])}), \
             patch("studio.query", side_effect=AssertionError), \
             patch("studio.ollama", return_value={"response": '{"status":"supported","ids":[1]}'}):
            result = studio.assistant(data, [old], [], None)
            self.assertEqual(result["hits"], [second[:2]])

    @patch("studio.ollama", side_effect=TimeoutError)
    def test_offline_passages(self, model):
        result = studio.local_evidence({}, "East?", [self.rows[0][:2]])
        self.assertEqual(result["evidence_status"], "offline")
        self.assertFalse(result["evidence_ids"])
        self.assertIn("Ollama", result["answer"])
