import unittest,subprocess,tempfile
from pathlib import Path
import app

CREATE = """
from reportlab.pdfgen.canvas import Canvas
from docx import Document
from pptx import Presentation
from openpyxl import Workbook
c=Canvas("sample.pdf")
c.drawString(50,700,"Library members borrow books for 21 days.")
c.save()
d=Document()
d.add_paragraph("Workshop starts on Monday.")
d.save("sample.docx")
p=Presentation()
p.slides.add_slide(p.slide_layouts[0]).shapes.title.text="Conference in Mumbai"
p.save("sample.pptx")
w=Workbook()
w.active.append(["City","Revenue"])
w.active.append(["Delhi",9876])
w.save("sample.xlsx")
"""

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)
        subprocess.run([app.PYTHON,"-c",CREATE],cwd=cls.root,check=True)
        (cls.root/"bad.pdf").write_bytes(b"broken")
        (cls.root/"bad.txt").write_text("forbidden")
        cls.rows,cls.notes=app.index(list(cls.root.iterdir()))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_formats(self):
        for word,location in [('library','page 1'),('workshop','body'),('conference','slide 1'),('Delhi','row 2')]:
            with self.subTest(word=word):
                self.assertIn(location,app.search(word,self.rows)[0][0])

    def test_invalid(self):
        self.assertFalse(app.search("forbidden",self.rows))
        self.assertTrue(any("cannot read" in s for s in self.notes))
        self.assertTrue(any("unsupported" in s for s in self.notes))

    def test_desktop(self):
        import tkinter as tk
        from unittest.mock import patch
        actual=tk.Tk.mainloop
        seen=[]
        def drive(win):
            widgets=win.winfo_children()
            buttons=[w for w in widgets if w.winfo_class()=="TButton"]
            def check():
                if buttons[1].instate(["!disabled"]):
                    seen.append(True)
                    win.destroy()
                else:
                    win.after(100,check)
            win.after(100,buttons[0].invoke)
            win.after(200,check)
            win.after(25000,win.destroy)
            actual(win)
        with patch("tkinter.filedialog.askopenfilenames",return_value=[str(self.root/"sample.pdf")]),patch.object(tk.Tk,"mainloop",drive):
            app.desktop()
        self.assertTrue(seen)
