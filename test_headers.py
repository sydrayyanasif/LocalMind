import unittest
from unittest.mock import patch
import studio

class HeaderTests(unittest.TestCase):
    @patch("studio.ollama",return_value={"response":"Asha Rao [1]"})
    def test_unlabelled_header(self,model):
        row=("profile.pdf / page 1","Asha Rao | Developer",studio.app.terms("Asha Rao Developer"))
        with patch.dict(studio.docs,{"profile.pdf":([row],[])},clear=True):
            for q in ["name","namw","what is my name","candidate's full name"]:
                result=studio.query(dict(names=["profile.pdf"],mode="ask",q=q))
                self.assertEqual(result["hits"],[row[:2]])
                self.assertIn("Asha Rao",model.call_args.args[1]["prompt"])
            self.assertFalse(studio.query(dict(names=["profile.pdf"],mode="search",q="company name"))["hits"])


    def test_typo_does_not_become_identity(self):
        name="unrelated_filename.pdf"
        rows=[(name+" / page 1","ASHA RAO India | demo@example.org",{}),
              (name+" / EDUCATION","School",{})]
        bad=dict(mode="mind",names=[name],q="nzme",answer="New Zealand Media Enterprises",hits=[])
        with patch.dict(studio.docs,{name:(rows,[])},clear=True):
            for q in ["nzme","NAME","name","nam e","N A M E","my fu ll na me?"]:
                d=dict(mode="mind",names=[name],q=q)
                result=studio.assistant(d,[bad],[{"body":"name is nzme"}],None)
                self.assertEqual(result["answer"],"Asha Rao [1]")
                self.assertEqual(result["hits"],[rows[0][:2]])

    def test_split_fields(self):
        for word in ("name","email","phone","experience","skills","education"):
            for i in range(1,len(word)):
                self.assertEqual(studio.repair_fields(word[:i]+" "+word[i:]),word)
        self.assertEqual(studio.repair_fields("company name"),"company name")
        self.assertFalse(studio.name_request(studio.repair_fields("company nam e")))
