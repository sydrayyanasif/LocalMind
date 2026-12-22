"""Regression checks for source binding, attribution and cross-file arithmetic."""
import unittest
from unittest.mock import patch

import app
import comparisons
import studio
import tabular


def rows(*bodies):
    return [(f"source{i}.pdf / page 1", body, app.terms(body)) for i, body in enumerate(bodies)]


class MultiTests(unittest.TestCase):
    def test_units_and_scope(self):
        data = rows("Delivery time is 2 weeks.", "Delivery time is 10 days.")
        result = comparisons.compare("Which has the shorter delivery time?", data, {})
        self.assertIn("source1.pdf lists the shorter", result["answer"])
        follow = comparisons.compare("By how much?", data, result)
        self.assertIn("4 days", follow["answer"])
        self.assertIsNone(comparisons.compare("By how much?", data[:1], result))
        self.assertIsNone(comparisons.compare("Which one has better support?", data, result))

    def test_same_duration_and_calendar_units(self):
        data = rows("Warranty is 1 year.", "Warranty is 12 months.")
        self.assertIn("match", comparisons.compare("Compare warranty", data, {})["answer"])
        data = rows("Warranty is 1 month.", "Warranty is 30 days.")
        self.assertIn("can't convert", comparisons.compare("Compare warranty", data, {})["answer"])

    def test_conflict_and_hypothetical(self):
        data = rows("Delta offers a 3-year warranty.", "Delta offers a 2-year warranty.",
                    "Delta may offer a 5-year warranty.")
        result = comparisons.compare("Do the documents agree about Delta's warranty?", data, {})
        self.assertIn("disagree", result["answer"])
        self.assertEqual(len(result["hits"]), 2)
        self.assertNotIn("5 years", result["answer"])
        self.assertIn("can't tell", comparisons.compare("Which figure should I trust?", data, result)["answer"])

    def test_cross_document_sheet_math(self):
        sheet = [("data.xlsx / Repairs row 2", "Office: West | Goal: 20 | Actual: 23", {}),
                 ("data.xlsx / Repairs row 3", "Office: East | Goal: 10 | Actual: 15", {})]
        result = tabular.aggregate("Which office exceeded its goal by more in percentage terms?", sheet)
        self.assertIn("East", result["answer"].split(".")[0])
        self.assertIn("50% above", result["answer"])
        total = tabular.aggregate("Total repairs across both offices?", sheet)
        self.assertIn("38", total["answer"])
        self.assertFalse(tabular.aggregate("Total repairs?", sheet + sheet)["hits"])
        self.assertIsNone(tabular.aggregate("Total refunds?", sheet))
        self.assertIsNone(tabular.aggregate("Total profit?", sheet))

    def test_exact_source_filter(self):
        names = ["notes.pdf", "other_notes.pdf"]
        self.assertEqual(studio.source_scope("Use notes.pdf only", names), [names[0]])
        with self.assertRaises(ValueError):
            studio.source_scope("Use missing.pdf only", names)

    def test_balanced_retrieval(self):
        many = [(f"a.pdf / page {i}", f"Policies and fees {i}", app.terms("policies fees")) for i in range(10)]
        other = [("b.pdf / page 1", "Policies", app.terms("policies"))]
        docs = {"a.pdf": (many, []), "b.pdf": (other, [])}
        with patch.dict(studio.docs, docs, clear=True):
            result = studio.query(dict(mode="search", names=list(docs), q="Compare policies and fees"))
        self.assertIn(other[0][:2], result["hits"])
        self.assertLessEqual(len(result["hits"]), 5)


class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.docs = {}
        for name, heading, job, project in [
            ("a.pdf", "KIM JONES Canada | kim@example.org", "Engineer May 2021 - April 2022", "Nova"),
            ("b.pdf", "PRIYA RAO India | priya@example.org", "Analyst Jan 2020 - Dec 2021", "Portal"),
        ]:
            entries = [(name+" / page 1", heading, {}),
                       (name+" / EXPERIENCE", job, {}),
                       (name+" / PROJECTS", project, {})]
            self.docs[name] = (entries, [])
        self.docs["a.pdf"][0].append(("a.pdf / EXPERIENCE", "Intern Nov 2020 - June 2021", {}))
        self.enterContext(patch.dict(studio.docs, self.docs, clear=True))
        self.enterContext(patch("studio.ollama", side_effect=AssertionError))
        self.history = []

    def ask(self, q):
        data = dict(q=q, names=list(self.docs), mode="mind")
        result = studio.assistant(data, self.history, [], None)
        self.history.append(dict(data, **result))
        return result["answer"]

    def test_experience_scope(self):
        self.assertIn("Priya Rao", self.ask("Which candidate has more experience excluding internships?"))
        self.assertIn("1 year more", self.ask("By how much?"))
        self.assertIn("6 months more", self.ask("And including internships?"))

    def test_contacts(self):
        self.assertIn("Which candidate", self.ask("What is her email?"))
        self.assertIn("Kim Jones - Canada", self.ask("Which country is listed for each candidate?"))
        self.assertIn("Priya Rao", self.ask("Which candidate worked on Portal?"))
        answer = self.ask("What is her email?")
        self.assertIn("priya@example.org", answer)
        self.assertNotIn("kim@example.org", answer)
        self.assertEqual({h[0].split(" / ")[0] for h in self.history[-1]["hits"]}, {"b.pdf"})

    def test_multiple_matches_do_not_resolve_person(self):
        self.docs["a.pdf"][0].append(("a.pdf / PROJECTS", "Portal", {}))
        self.ask("Who worked on Portal?")
        self.assertIn("Which candidate", self.ask("What is her email?"))
