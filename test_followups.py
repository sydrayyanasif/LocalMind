import unittest
from unittest.mock import patch
import studio


class Followups(unittest.TestCase):
    def setUp(self):
        rows = [("cv / PROFESSIONAL EXPERIENCE", "Intern July 2022 - February 2023", {}),
                ("cv / PROFESSIONAL EXPERIENCE", "Engineer January 2023 - December 2024", {}),
                ("cv / PROJECTS", "Atlas July 2024 - September 2024 Python and Flask", {}),
                ("cv / PROJECTS", "Beacon January 2023 - June 2023 React and SQLite", {})]
        self.history = []
        self.enterContext(patch.dict(studio.docs, {"cv": (rows, []),
            "other": ([("other", "JANE DOE Canada | jane@example.org", {})], [])}, clear=True))
        self.enterContext(patch("studio.ollama", side_effect=AssertionError))

    def ask(self, question, name="cv"):
        request = dict(q=question, names=[name], mode="mind")
        result = studio.assistant(request, self.history[-3:], [], None)
        self.history.append(dict(request, **result))
        for label, _ in result["hits"]:
            self.assertTrue(label.startswith(name))
        return result["answer"]

    def test_overlap(self):
        self.assertIn("30 months including", self.ask("How many months of experience including internships?"))
        self.assertTrue(self.ask("And excluding them?").startswith("About 24 months excluding"))
        self.assertIn("[2]", self.history[-1]["answer"])

    def test_project_chain(self):
        self.assertEqual(self.ask("Which projects did she build?"), "Atlas [1]\nBeacon [2]")
        self.assertIn("React and SQLite", self.ask("What technology did she use in the second one?"))
        self.assertIn("Beacon spanned 6 months", self.ask("How long did that one last?"))
        self.assertIn("Atlas spanned 3 months", self.ask("What about the first one?"))
        self.assertIn("only 2", self.ask("What about the third one?"))

    def test_ambiguity(self):
        self.ask("live projects")
        self.assertIn("Which project", self.ask("How long did it last?"))

    def test_missing_and_switch(self):
        self.assertIn("Atlas", self.ask("Which project used Flask?"))
        self.assertIn("couldn't find", self.ask("Which project used Java?"))
        self.assertIn("couldn't find", self.ask("What is her salary?"))
        self.assertEqual(self.ask("country", "other"), "Canada [1]")
        self.assertEqual(self.ask("And her email?", "other"), "jane@example.org [1]")
