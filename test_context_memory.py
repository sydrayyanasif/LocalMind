import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import grounding
import studio
from storage import Store


class ContextMemoryTests(unittest.TestCase):
    def test_recent_context_persists_and_is_chat_scoped(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "library.sqlite3"
            store = Store(path)
            for i in range(15):
                store.save("one", {"q": f"question {i}", "answer": "ok", "names": [], "mode": "mind", "source_versions": {}})
            store.save("two", {"q": "private other chat", "source_versions": {}})
            store = Store(path)
            _, history = store.context("one", [])
            self.assertEqual(len(history), 15)
            self.assertEqual(history[0]["q"], "question 0")
            self.assertFalse(any(t["q"] == "private other chat" for t in history))
            with patch("studio.ollama", return_value={"response": "ok"}) as model:
                studio.assistant(dict(q="What did I say?", names=[], mode="mind"), history, [], None)
            prompt = model.call_args.args[1]["prompt"]
            self.assertIn("question 7", prompt)
            self.assertNotIn("question 6", prompt)

    def test_document_questions_are_bounded_and_do_not_include_answers(self):
        prior = [{"q": str(i), "answer": "unsupported assertion"} for i in range(10)]
        request = grounding.selection_request("model", "follow up", [("x", "source")], prior)
        data = json.loads(request["prompt"])
        self.assertEqual(data["previous_questions"], [str(i) for i in range(2, 10)])
        self.assertNotIn("unsupported assertion", request["prompt"])

    def test_older_relevant_user_turn_is_selected(self):
        turns = [dict(q="My project codename is Tamarind", answer="ok", names=[], mode="mind")]
        turns.extend(dict(q=f"Unrelated conversation {i}", answer="ok", names=[], mode="mind") for i in range(20))
        chosen = studio.relevant_history("What was the project codename?", turns)
        self.assertIn("Tamarind", chosen[0]["q"])
        self.assertLessEqual(len(chosen), 12)

    def test_remember_request_does_not_claim_saved(self):
        answer = studio.assistant(dict(q="My codename is Tamarind. Please remember this.", names=[]), [], [], None)["answer"]
        self.assertIn("To keep it as a saved memory", answer)
