"""Live mixed-source acceptance tests. All four documents stay selected."""
import argparse
from functools import partial
from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from reportlab.pdfgen.canvas import Canvas
from evaluate_local import main
from evaluate_multi import evaluate

PDF, WORD, SLIDES, BOOK = "Bid-A.pdf", "Bid-B.docx", "Rules.pptx", "Dispatch.xlsx"
ALL = [PDF, WORD, SLIDES, BOOK]


def fixtures(folder):
    pdf = Canvas(str(folder / PDF))
    pdf.drawString(50, 710, "Cobalt's response time is 5 hours. Cobalt offers a 24-month warranty.")
    pdf.save()
    doc = Document()
    doc.add_paragraph("Maple's response time is 9 hours. Maple offers a 36-month warranty.")
    doc.save(folder / WORD)
    slides = Presentation()
    slides.slides.add_slide(slides.slide_layouts[0]).shapes.title.text = (
        "Qualification requires at least 90% of target and a response time of at most 6 hours.")
    slides.slides.add_slide(slides.slide_layouts[0]).shapes.title.text = (
        "The award decision was deferred. No contract has been signed.")
    slides.save(folder / SLIDES)
    book = Workbook()
    book.active.title = "Deliveries"
    for row in [("Supplier", "Target", "Actual"), ("Maple", 50, 60), ("Cobalt", 200, 190)]:
        book.active.append(row)
    book.save(folder / BOOK)


CASES = [
    (ALL, "Which supplier qualifies under the slide rules? Check deliveries and response time.",
     ["Cobalt qualifies", "95%", "5 hours", "Maple does not qualify", "120%", "9 hours"], ALL),
    (ALL, "Why didn't Maple qualify?", ["Maple", "9 hours", "6 hours", "120%"], [WORD, SLIDES, BOOK]),
    (ALL, "What about Cobalt?", ["Cobalt qualifies", "95%", "5 hours"], [PDF, SLIDES, BOOK]),
    (ALL, "Show me the evidence", ["Cobalt", "190", "90%"], [PDF, SLIDES, BOOK]),
    (ALL, "Would both qualify if the response time limit were 10 hours?",
     ["hypothetical|scenario", "Cobalt qualifies", "Maple qualifies", "10 hours"], ALL),
    (ALL, "And under the original rules?", ["6 hours", "Maple does not qualify", "Cobalt qualifies"], ALL),
    (ALL, "Did the qualifying supplier actually win the contract?", ["deferred|no contract"], [SLIDES]),
    (ALL, "Which supplier has the longer warranty?", ["Maple", "36 months", "24 months"], [PDF, WORD]),
    (ALL, "By how much?", ["12 months"], [PDF, WORD]),
    (ALL, "Which supplier responded faster and by how much?", ["Cobalt", "4 hours"], [PDF, WORD]),
    (ALL, "What percentage of the combined delivery target was achieved across both suppliers?",
     ["250", "100%"], [BOOK]),
    (ALL, "Did both suppliers individually meet their targets?", ["Maple", "120%", "Cobalt", "95%"], [BOOK]),
    (ALL, "How many more deliveries would Cobalt need to meet its target?", ["10", "190", "200"], [BOOK]),
    (ALL, "What was their total profit?", ["couldn't|can't|unavailable"], []),
]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["ask", "mind"], default="mind")
    main(fixtures, partial(evaluate, mode=parser.parse_args().mode, cases=CASES))
