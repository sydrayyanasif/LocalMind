import unittest
from unittest.mock import patch

import grounding
import studio


class GroundingTests(unittest.TestCase):
    hits = [("profile / projects", "Built a weather dashboard with Flask.")]
    selection = '{"status":"supported","ids":[1]}'

    def test_untrusted_output(self):
        for raw in ["It was profitable [1]", "null", '{"status":"supported","ids":[true]}',
                    '{"status":"supported","ids":[0]}', '{"status":"supported","ids":[2]}',
                    '{"status":"supported","ids":[]}']:
            self.assertEqual(grounding.render(raw, "Profit?", self.hits), grounding.MISSING)

    def test_purpose_requires_evidence(self):
        answer = grounding.render(self.selection, "What was its purpose?", self.hits)
        self.assertIn("doesn't give", answer)
        self.assertIn("dashboard", answer)
        actual = [("report", "We chose SQLite because offline access was essential.")]
        answer = grounding.render(self.selection, "Why SQLite?", actual)
        self.assertIn("offline access", answer)
        self.assertNotIn("doesn't give", answer)

    def test_missed_comparison(self):
        raw = '{"status":"missing","ids":[]}'
        hits = [("report", "The target was 800 registrations. Actual registrations were 470.")]
        answer = grounding.render(raw, "Registrations versus target?", hits)
        self.assertIn("800", answer)
        self.assertIn("470", answer)
        answer = grounding.render(raw, "How much revenue?", hits)
        self.assertIn("couldn't find", answer)
        self.assertNotIn("470", answer)
        self.assertNotIn("[1]", grounding.render('{"status":"missing","ids":[1]}', "Profit?", hits))

    def test_qualifications(self):
        text = "Report. Wait times fell. No causal link was established. Other details."
        self.assertEqual(grounding.focused_text("Did wait times fall?", text),
                         "Wait times fell. No causal link was established.")
        text = "Summary. Target was 800 registrations. Actual registrations were 470."
        self.assertIn("800 registrations. Actual registrations were 470",
                      grounding.focused_text("Compare registrations against target", text))

    def test_excerpts_are_exact_substrings_of_cited_passages(self):
        hits = [("a / page 1", "Summary. The term is 18 months. No accidental damage is covered. Other details.")]
        result = grounding.resolve(self.selection, "What is the term?", hits)
        self.assertIn(result["evidence_excerpts"]["1"], hits[0][1])
        self.assertEqual(result["evidence_ids"], [1])

    def test_no_model_prose_in_events_or_history(self):
        row = (*self.hits[0], studio.app.terms(self.hits[0][1]))
        data = dict(q="What was built with Flask?", names=["profile"], mode="mind")
        old = dict(data, hits=self.hits, answer="Invented story [1]")
        events = []
        raw = '{"status":"supported","ids":[1],"text":"Invented story [1]"}'
        with patch.dict(studio.docs, {"profile": ([row], [])}), \
             patch("studio.ollama", return_value={"response": raw}) as model:
            result = studio.assistant(data, [old], [], events.append)
            self.assertIn("dashboard", result["answer"])
            self.assertNotIn("Invented story", str((events, result, model.call_args)))
            self.assertFalse(any("token" in event for event in events))
