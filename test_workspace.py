import io
import json
from array import array
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import app
import studio
from storage import Store


class WorkspaceTests(unittest.TestCase):
    def test_reopen_and_delete(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "index.db"
            store = Store(path)
            name = "Report.xlsx"
            rows = [(name+" / 2025 row 2","City: Delhi | Revenue: 75",{})]
            vec = [array("f",[.5,.75]*192)]
            store.add(name,rows,vec)
            store.save("one",dict(q="Revenue?",answer="75",hits=[rows[0][:2]]))
            store = Store(path)
            passages,loaded = store.load()[name]
            self.assertEqual(loaded,vec)
            self.assertIn("2025",passages[0][2])
            self.assertEqual(store.chats()[0]["title"],"Revenue?")
            store.remove(name)
            self.assertFalse(store.load())
            self.assertEqual(store.history("one")[0]["answer"],"75")
            store.delete_chat("one")
            self.assertFalse(Store(path).chats())

    def test_stream(self):
        lines = ({"response":"A"},{"response":" B"},{"done":True})
        body = b"".join(json.dumps(item).encode()+b"\n" for item in lines)
        events = []
        with patch("studio.urlopen",return_value=io.BytesIO(body)):
            self.assertEqual(studio.stream_answer({},events.append),"A B")
        self.assertEqual(events,[{"token":"A"},{"token":" B"}])

    def test_partial_stream_not_accepted(self):
        with patch("studio.urlopen",return_value=io.BytesIO(b'{"response":"partial"}\n')):
            with self.assertRaises(ValueError):
                studio.stream_answer({},lambda msg: None)

    def test_follow_up_scope(self):
        name = "memo.pdf"
        body = "The launch date is Saturday."
        doc = ([(name+" / page 1",body,app.terms(body))],[])
        history = [dict(q="What is the launch date?",answer="Saturday",names=[name],mode="ask")]
        request = dict(names=[name],q="When was that?",mode="ask")
        with patch.dict(studio.docs,{name:doc},clear=True),patch("studio.ollama",return_value={"response":"Saturday"}) as model:
            self.assertTrue(studio.query(request,history)["hits"])
            self.assertIn("What is the launch date?",model.call_args.args[1]["prompt"])
            history[0]["names"]=["private.xlsx"]
            self.assertFalse(studio.query(request,history)["hits"])
            model.assert_called_once()

    def test_numeric_anchor_reranking(self):
        name="budget.xlsx"
        rows=[(f"{name} / {year} row 2","Delhi revenue",app.terms(f"{year} Delhi revenue"))
              for year in range(2020,2027)]
        with patch.dict(studio.docs,{name:(rows,[])},clear=True):
            result=studio.query(dict(q="Delhi revenue 2021",names=[name],mode="search"))
            self.assertIn("2021",result["hits"][0][0])
