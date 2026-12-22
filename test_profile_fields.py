import unittest
from unittest.mock import patch
import studio


class ProfileTest(unittest.TestCase):
    def setUp(self):
        data = {"a.pdf": ([("a.pdf / page 1","Demo User India | demo@example.org",{}),
                           ("a.pdf / PROJECTS","PROJECTS Atlas July 2025 - Present",{}),
                           ("a.pdf / EDUCATION","Paris 2021",{})],[]),
                "b.pdf": ([("b.pdf / page 1","Demo User | UK | example@example.org",{}),
                           ("b.pdf / Skills","Worked on live projects in London",{})],[])}
        context=patch.dict(studio.docs,data,clear=True)
        context.start()
        self.addCleanup(context.stop)

    def test_country(self):
        for q in ["no just country","okay tell me about where he live?"]:
            result=studio.assistant(dict(names=["a.pdf"],q=q),[],[],None)
            self.assertIn("India", result["answer"])
            self.assertEqual(len(result["hits"]),1)
            self.assertTrue(result["hits"][0][0].startswith("a.pdf"))
        self.assertIn("Select one",studio.assistant(dict(names=list(studio.docs),q="country"),[],[],None)["answer"])

    def test_age(self):
        self.assertFalse(studio.query(dict(names=["a.pdf"],q="age",mode="ask"))["hits"])

    def test_projects(self):
        results=[studio.assistant(dict(names=["a.pdf"],q=q),[],[],None) for q in ["projects","live projects"]]
        self.assertEqual(*results)
        self.assertEqual(results[0]["answer"],"Atlas [1]")
        self.assertEqual(studio.repair_fields("explain my live projects"),"explain my projects")
