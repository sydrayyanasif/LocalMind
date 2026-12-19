import unittest
from unittest.mock import patch
import studio
import app

class OverviewTests(unittest.TestCase):
    def setUp(self):
        self.name="test.pdf"
        self.rows=[("test.pdf / page 1","Library loans last 21 days.",app.terms("Library loans last 21 days."))]
        context=patch.dict(studio.docs,{self.name:(self.rows,[])},clear=True)
        context.start()
        self.addCleanup(context.stop)

    @patch("studio.groq_client.generate",side_effect=AssertionError)
    @patch("studio.ollama",side_effect=AssertionError)
    def test_evidence(self,local,cloud):
        for q in ["what is in this","what is in thia","what is this","What's in this PDF?"]:
            result=studio.query(dict(names=[self.name],q=q,mode="search",provider="groq"))
            self.assertIn("21 days",result["hits"][0][1])
        self.assertFalse(studio.query(dict(names=[self.name],q="satellites",mode="search"))["hits"])
        self.assertIn("Hi!",studio.query(dict(names=[self.name],q="hi",mode="search"))["answer"])

    @patch("studio.ollama",return_value={"response":"Library policy [1]"})
    def test_ask(self,model):
        studio.query(dict(names=[self.name],q="what is this",mode="ask"))
        self.assertIn("Summarize",model.call_args.args[1]["system"])
        self.assertIn("21 days",model.call_args.args[1]["prompt"])
