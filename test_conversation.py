import unittest
from unittest.mock import patch

import conversation
import studio

REPORT = ("pilot / page 1", "The target was 800 registrations. Actual registrations were 470. "
          "Median wait fell from 24 to 18 minutes. No causal conclusion was established.")


class ConversationTests(unittest.TestCase):
    def test_two_topics_within_one_passage(self):
        def ask(q, previous=None):
            return conversation.metric_answer(q, [REPORT], [previous] if previous else [])
        result = ask("Did we meet our registration target?")
        self.assertIn("330 short", result["answer"])
        result = ask("By how much?", result)
        self.assertIn("800 - 470", result["answer"])
        result = ask("What percentage of the target was that?", result)
        self.assertIn("58.75%", result["answer"])
        self.assertIn("41.25%", result["answer"])
        result = ask("How did the median wait change?", result)
        self.assertIn("6-minute decrease", result["answer"])
        result = ask("And as a percentage?", result)
        self.assertIn("25%", result["answer"])
        self.assertIsNone(ask("Did the pilot cause that?", result))
        self.assertIsNone(ask("How much money did that save?", result))

    def test_zero_and_ambiguous(self):
        q = "What percentage of the ticket target?"
        zero = ("log", "The target was 0 tickets. Actual tickets were 6.")
        self.assertIn("zero baseline", conversation.metric_answer(q, [zero], [])["answer"])
        other = ("log 2", "The target was 20 tickets. Actual tickets were 8.")
        self.assertIsNone(conversation.metric_answer(q, [zero, other], []))
        self.assertIsNone(conversation.metric_answer(q, [REPORT], []))
        self.assertIsNone(conversation.metric_answer("By how much?", [REPORT], []))

    def test_proof_scope(self):
        previous = dict(names=["pilot"], mode="mind", answer="Guess [1]", hits=[REPORT])
        changed = [("pilot / page 1", "Different document", {})]
        result = conversation.proof("How do you know?", previous, changed)
        self.assertFalse(result["hits"])
        with patch.dict(studio.docs, {"new": (changed, [])}, clear=True):
            result = studio.assistant(dict(names=["new"], q="Show me the evidence"), [previous], [], None)
            self.assertFalse(result["hits"])
            self.assertNotIn("470", result["answer"])

    def test_proof_only_uses_cited_evidence(self):
        previous = dict(answer="A claim [2]", hits=[("one", "irrelevant"), REPORT])
        result = conversation.proof("Show me the evidence", previous,
                                    [("one", "irrelevant", {}), (*REPORT, {})])
        self.assertEqual(result["hits"], [REPORT])
        self.assertIn("[1]", result["answer"])
        self.assertNotIn("irrelevant", result["answer"])

    def test_explanations(self):
        answer = conversation.response("Why?", [(1, "Built a budgeting app.")])
        self.assertIn("doesn't give", answer)
        reason = conversation.response("Why SQLite?", [(2, "We chose SQLite because offline access mattered.")])
        self.assertEqual(reason, "They chose SQLite because offline access mattered. [2]")
        denial = conversation.response("Did it cause that?", [(1, REPORT[1])])
        self.assertIn("No causal conclusion", denial)
