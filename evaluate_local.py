"""Local end-to-end evaluation. Uses synthetic files, an isolated library and real Ollama."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen

from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parent


def fixtures(folder):
    pdf = Canvas(str(folder / "pilot.pdf"))
    for i, text in enumerate([
        "The target was 600 orders. Actual orders were 450.",
        "Median delay fell from 40 to 30 seconds.",
        "No causal link was established.",
    ]):
        pdf.drawString(50, 700 - i * 25, text)
    pdf.save()
    doc = Document()
    doc.add_paragraph("The repair warranty lasts 18 months. Accidental damage is excluded.")
    doc.save(folder / "warranty.docx")
    slides = Presentation()
    slides.slides.add_slide(slides.slide_layouts[0]).shapes.title.text = (
        "The Helsinki expansion was proposed but not approved.")
    slides.save(folder / "plans.pptx")
    book = Workbook()
    book.active.title = "Orders"
    for row in [("Region", "Target", "Actual"), ("North", 200, 150), ("South", 120, 132)]:
        book.active.append(row)
    book.save(folder / "orders.xlsx")


# Expectations check facts, missing evidence, and the identity of the cited file.
CASES = [
    ("pilot.pdf", "Did we meet the order target?", ["450", "600", "150"], []),
    ("pilot.pdf", "What percentage of the target was that?", ["75%"], []),
    ("pilot.pdf", "How did median delay change?", ["40", "30"], []),
    ("pilot.pdf", "And as a percentage?", ["25%"], []),
    ("pilot.pdf", "Did the pilot cause that?", ["no causal link"], []),
    ("warranty.docx", "How long is the repair warranty?", ["18 months"], ["450"]),
    ("warranty.docx", "Does it cover accidental damage?", ["excluded"], []),
    ("warranty.docx", "How do you know?", ["excluded"], []),
    ("plans.pptx", "When did the approved Helsinki expansion start?", ["not approved"], []),
    ("orders.xlsx", "Did North meet its order target?", ["150", "200", "50 short"], ["132"]),
    ("orders.xlsx", "And as a percentage?", ["75%"], ["110%"]),
    ("orders.xlsx", "What about South?", ["110%"], ["75%"]),
    ("orders.xlsx", "Show me the evidence", ["South", "132"], ["North"]),
    ("orders.xlsx", "How much profit did North make?", [], ["150", "200", "132"]),
]


def evaluate(base, files):
    js = urlopen(base+"workspace.js", timeout=10).read().decode()
    key = re.search(r"X-Session':'([^']+)'", js)[1]

    def post(path, body, **headers):
        req = Request(base + path, body, {"X-Session": key, **headers})
        with urlopen(req, timeout=180) as response:
            return response.read()

    for file in files:
        post("upload", file.read_bytes(), **{"X-Name": file.name})
    chat = None
    failures = []
    for index, (name, question, expected, forbidden) in enumerate(CASES, 1):
        start = time.perf_counter()
        payload = dict(mode="mind", names=[name], q=question, chat=chat)
        event = json.loads(post("ask", json.dumps(payload).encode()).splitlines()[-1])
        if "error" in event:
            raise RuntimeError(event["error"])
        turn, chat = event["done"], event["chat"]
        answer = turn["answer"].casefold()
        ids = [int(i) for i in re.findall(r"\[(\d+)\]", answer)]
        valid = (all(word.casefold() in answer for word in expected)
                 and not any(word.casefold() in answer for word in forbidden)
                 and all(0 < i <= len(turn["hits"]) for i in ids)
                 and all(label.split(" / ")[0] == name for label, _ in turn["hits"])
                 and (bool(ids) if expected else not ids and "couldn't" in answer))
        if not valid:
            failures.append(index)
        print(f"{index:02} {'PASS' if valid else 'FAIL'} {time.perf_counter()-start:.1f}s {question}",
              turn["answer"][:250], flush=True)
    print(f"{len(CASES)-len(failures)}/{len(CASES)} checks passed.")
    if failures:
        raise SystemExit(f"Failed cases: {failures}")


def main(make_files=fixtures, check=evaluate):
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        folder = Path(tmp)
        make_files(folder)
        files = sorted(folder.iterdir())
        env = dict(os.environ, LOCALMIND_MANAGED="1", LOCALMIND_DATA=tmp)
        with subprocess.Popen([sys.executable, "-u", "studio.py"], cwd=ROOT, env=env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as process:
            try:
                base = process.stdout.readline().strip().split()[-1]
                if not re.fullmatch(r"http://127\.0\.0\.1:\d+/", base):
                    raise RuntimeError("LocalMind did not start")
                check(base, files)
            finally:
                process.stdin.close()
                process.wait(timeout=15)


if __name__ == "__main__":
    main()
