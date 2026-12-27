"""Run cross-document conversations against a disposable local server."""
import json
import re
from urllib.request import Request, urlopen

from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from reportlab.pdfgen.canvas import Canvas

import evaluate_local

PDF, WORD, SLIDES, SHEET = "Orion.pdf", "Luna.docx", "Review.pptx", "Orders.xlsx"
ALL = [PDF, WORD, SLIDES, SHEET]
BOTH = [PDF, WORD]


def fixtures(folder):
    pdf = Canvas(str(folder / PDF))
    pdf.drawString(50, 720, "Orion offers a 24-month warranty. Response time is 8 hours.")
    pdf.drawString(50, 690, "Accidental damage is excluded.")
    pdf.save()
    doc = Document()
    doc.add_paragraph("Luna offers a 12-month warranty. Response time is 4 hours.")
    doc.add_paragraph("Accidental damage is covered.")
    doc.save(folder / WORD)
    slides = Presentation()
    slides.slides.add_slide(slides.slide_layouts[0]).shapes.title.text = (
        "Orion offers an 18-month warranty. The vendor decision was postponed.")
    slides.save(folder / SLIDES)
    book = Workbook()
    book.active.title = "Shipments"
    for row in [("Supplier", "Target", "Actual"), ("Orion", 500, 375), ("Luna", 250, 300)]:
        book.active.append(row)
    book.save(folder / SHEET)


# Require the exact set of cited files, even when several are selected.
CASES = [
    (BOTH, "Which supplier offers the longer warranty?", ["Orion", "24", "12"], BOTH),
    (BOTH, "By how much?", ["12 months"], BOTH),
    (BOTH, "What about response time?", ["8 hours", "4 hours", "Luna"], BOTH),
    (BOTH, "Which one responds faster and by how much?", ["Luna", "4 hours"], BOTH),
    (BOTH, "Show me the evidence", ["8 hours", "4 hours"], BOTH),
    (ALL, "Do the files agree on Orion's warranty?", ["24", "18", "disagree|conflict|differ"], [PDF, SLIDES]),
    (ALL, "Which figure should I trust?", ["can't|cannot|unclear|verify|confirm"], [PDF, SLIDES]),
    (ALL, "What does Orion.pdf alone say about the warranty?", ["24"], [PDF]),
    (ALL, "Who won the vendor decision?", ["postponed"], [SLIDES]),
    (ALL, "Did Orion meet its shipment target?", ["375", "125 short"], [SHEET]),
    (ALL, "And as a percentage?", ["75%"], [SHEET]),
    (ALL, "What about Luna?", ["120%"], [SHEET]),
    (ALL, "Which supplier beat its target by more in percentage terms?", ["Luna", "20%", "75%"], [SHEET]),
    (ALL, "How many shipments were made in total across both suppliers?", ["675"], [SHEET]),
    (BOTH, "Compare accidental damage coverage for both suppliers.", ["Orion.pdf[^\\n]*excluded", "Luna.docx[^\\n]*covered"], BOTH),
    ([WORD], "How long is the warranty?", ["12"], [WORD]),
]


def evaluate(base, files, mode="mind", cases=CASES):
    key = re.search("X-Session':'([^']+)'", urlopen(base+"workspace.js", timeout=10).read().decode())[1]

    def post(path, body, **headers):
        with urlopen(Request(base+path, body, {"X-Session": key, **headers}), timeout=180) as r:
            return r.read()

    for f in files:
        post("upload", f.read_bytes(), **{"X-Name": f.name})
    chat = None
    failures = []
    for i, (names, q, required, sources) in enumerate(cases, 1):
        payload = dict(q=q, mode=mode, names=names, chat=chat)
        event = json.loads(post("ask", json.dumps(payload).encode()).splitlines()[-1])
        turn, chat = event["done"], event["chat"]
        answer = turn["answer"]
        ids = [int(n) for n in re.findall(r"\[(\d+)\]", answer)]
        cited = {turn["hits"][n-1][0].split(" / ")[0] for n in ids if 0 < n <= len(turn["hits"])}
        ok = (cited == set(sources) and all(0 < n <= len(turn["hits"]) for n in ids)
              and all(re.search(pattern, answer, re.I) for pattern in required))
        if not ok:
            failures.append(i)
        print(i, "PASS" if ok else "FAIL", answer[:300], sorted(cited), flush=True)
    print(len(cases)-len(failures), "passed out of", len(cases))
    if failures:
        raise SystemExit(f"Failed: {failures}")


if __name__ == "__main__":
    import argparse
    from functools import partial
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["ask", "mind"], default="mind")
    evaluate_local.main(fixtures, partial(evaluate, mode=parser.parse_args().mode))
