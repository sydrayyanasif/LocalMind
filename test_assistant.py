import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
import app, studio
from storage import Store


class LocalAssistantTests(unittest.TestCase):
    def test_memory_lifecycle(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"test.sqlite3"
            db = Store(path)
            db.write_note("Learn Spanish")
            note = Store(path).notes()[0]
            db.write_note("Learn Japanese",note["id"])
            self.assertEqual(Store(path).notes()[0]["body"],"Learn Japanese")
            db.forget_note(note["id"])
            self.assertEqual(Store(path).notes(),[])
            with self.assertRaises(ValueError):
                db.write_note("   ")

    @patch("studio.groq_client.generate",side_effect=AssertionError)
    @patch("studio.ollama",return_value={"response":"Juniper"})
    def test_local_only(self,model,cloud):
        request = dict(q="My pet?",names=[],mode="mind",provider="groq")
        saved = [{"body":"My pet is Juniper"}]
        result = studio.assistant(request,[],saved,None)
        self.assertEqual(result["provider"],"local")
        self.assertIn("Juniper",model.call_args.args[1]["prompt"])
        studio.assistant(request,[],[],None)
        self.assertNotIn("Juniper",model.call_args.args[1]["prompt"])
        cloud.assert_not_called()

    @patch("studio.ollama",return_value={"response":"ok"})
    def test_source_boundary(self,model):
        previous = dict(q="Old project",answer="private detail",names=["other.pdf"],mode="mind",hits=[])
        request = dict(q="Continue",names=[],mode="mind")
        studio.assistant(request,[previous],[],None)
        self.assertNotIn("private detail",model.call_args.args[1]["prompt"])
        previous["names"]=[]
        studio.assistant(request,[previous],[],None)
        self.assertIn("private detail",model.call_args.args[1]["prompt"])

    @patch("studio.ollama",return_value={"response":"Friday [1]"})
    def test_document_followup(self,model):
        row=("guide.pdf / page 1","Opening day is Friday.",app.terms("Opening day is Friday."))
        previous=dict(q="Opening day?",answer="Friday",names=["guide.pdf"],mode="mind",hits=[row[:2]])
        with patch.dict(studio.docs,{"guide.pdf":([row],[])},clear=True):
            result=studio.assistant(dict(q="Explain that",names=["guide.pdf"]),[previous],[],None)
            self.assertEqual(result["hits"],[row[:2]])

    @patch("studio.ollama",return_value={"response":"ok"})
    def test_possessive_followup(self, model):
        row = ("cv / PROJECTS", "Atlas weather dashboard", {})
        previous = dict(q="What was built?", answer="Atlas [1]", names=["cv"], mode="mind", hits=[row[:2]])
        with patch.dict(studio.docs, {"cv": ([row], [])}), patch("studio.query", return_value={"hits": []}):
            request = dict(q="What was its purpose?", names=["cv"])
            self.assertEqual(studio.assistant(request, [previous], [], None)["hits"], [row[:2]])
            model.return_value = {"response": "Unsupported [1]"}
            self.assertNotIn("[1]", studio.assistant(request, [], [], None)["answer"])

    @patch("studio.ollama",return_value={"response":"ok"})
    def test_note_ranking(self,model):
        notes=[{"body":"Unrelated "+str(i)} for i in range(8)]+[{"body":"My favorite flower is jasmine"}]
        studio.assistant(dict(q="Favorite flower?",names=[]),[],notes,None)
        prompt=model.call_args.args[1]["prompt"]
        self.assertIn("jasmine",prompt)
        self.assertNotIn("Unrelated 7",prompt)
