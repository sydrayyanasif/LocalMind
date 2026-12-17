import unittest, tempfile, subprocess
from pathlib import Path
from unittest.mock import patch
import studio, test_app, app

class StudioTest(unittest.TestCase):
    @patch("studio.vectors",side_effect=OSError)
    def test_keyword_fallback(self,mock):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([app.PYTHON,"-c",test_app.CREATE],cwd=tmp,check=True)
            try:
                for p in Path(tmp).iterdir():
                    studio.upload(p.name,p.read_bytes())
                self.assertEqual(len(studio.docs),4)
                with self.assertRaises(ValueError):
                    studio.upload("x.txt",b"hi")
                result=studio.query(dict(names=["sample.xlsx"],mode="search",q="Delhi"))
                self.assertIn("9876",result["hits"][0][1])
                with self.assertRaises(ValueError):
                    studio.query(dict(names=list(studio.docs),mode="compare",q="compare"))
            finally:
                studio.docs.clear()


    def test_balanced_summary(self):
        docs={name:([(name+"/ body",str(i),{}) for i in range(count)],[])
              for name,count in (("a",12),("b",1),("c",1))}
        with patch.dict(studio.docs,docs,clear=True), patch("studio.ollama",return_value={"response":"ok"}):
            result=studio.query(dict(names=list(docs),mode="summary",q="Summarize"))
            self.assertEqual(len(result["hits"]),6)
            self.assertEqual({label[0] for label,_ in result["hits"]},set(docs))

    def test_question_limit(self):
        with self.assertRaisesRegex(ValueError,"1,500"):
            studio.query(dict(names=["test.pdf"],mode="ask",q="x"*1501))

    def test_browser_is_default(self):
        with patch("sys.argv",["app.py"]), patch("studio.main") as browser, patch("app.desktop") as desktop:
            app.main()
            browser.assert_called_once()
            desktop.assert_not_called()

    def test_classic_is_explicit(self):
        with patch("sys.argv",["app.py","--desktop"]), patch("app.desktop") as desktop:
            app.main()
            desktop.assert_called_once()
