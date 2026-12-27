"""Compare LocalMind Find evidence with and without local MiniLM embeddings."""
import csv
import json
from pathlib import Path
from unittest.mock import patch

import app
import studio


# Each passage has one direct query and one paraphrase with the same gold ID.
CASES = [
    ("Harbor Library members may borrow books for 21 days.",
     "How long may Harbor members borrow books?", "When are novels due back at the seaside branch?"),
    ("Hill Library members may borrow books for 14 days.",
     "How long may Hill Library members borrow books?", "What is the hillside branch's lending period?"),
    ("Harbor Library charges a late fee of two dollars per day.",
     "What late fee does Harbor charge?", "What does an overdue return cost at Harbor?"),
    ("Hill Library opens its reading room at 10 am on weekdays.",
     "When does the Hill reading room open on weekdays?", "When can I start studying at Hill on Tuesday?"),
    ("Battery repairs are covered by the warranty for 18 months.",
     "How many months does the battery warranty cover?", "How long is the power cell guaranteed?"),
    ("The screen repair warranty excludes accidental damage.",
     "Does the screen warranty cover accidental damage?", "Is a dropped display eligible for a free fix?"),
    ("Refunds require the original receipt within 30 days of purchase.",
     "What receipt is required for refunds?", "How do I get my money back after buying something?"),
    ("Exchanges require unopened packaging and a valid order number.",
     "What packaging is required for exchanges?", "Can I swap a product after breaking the seal?"),
    ("The North depot shipped 450 orders against a target of 600.",
     "How many orders did the North depot ship?", "How many parcels left the northern warehouse?"),
    ("The South depot shipped 132 orders against a target of 120.",
     "What was the South depot order target?", "What was the southern warehouse delivery goal?"),
    ("Median processing delay fell from 40 seconds to 30 seconds.",
     "How did median processing delay change?", "Did the typical wait time improve?"),
    ("The Helsinki expansion was proposed but never approved.",
     "Was the Helsinki expansion approved?", "Did the new Finnish office get the green light?"),
]
ABSENT = [
    "What is the Harbor parking fee?", "Does Hill offer free Wi-Fi?",
    "What is the battery replacement price?", "Who handles refund complaints?",
    "What profit did the North depot earn?", "How many employees work in Helsinki?",
]


def run():
    rows = [(f"P{i:02}", text, app.terms(text)) for i, (text, *_) in enumerate(CASES, 1)]
    cases = [(kind, question, label) for (label, *_), (_, direct, paraphrase) in zip(rows, CASES)
             for kind, question in (("Direct", direct), ("Paraphrase", paraphrase))]
    cases.extend(("Absent", q, "") for q in ABSENT)
    # Precompute once so a failed Ollama call stops the run instead of silently
    # turning hybrid retrieval into a second keyword run.
    passages = studio.vectors([row[1] for row in rows])
    questions = studio.vectors([q for _, q, _ in cases])
    if (len(passages) != len(rows) or len(questions) != len(cases)
            or any(len(v) != 384 for v in passages + questions)):
        raise ValueError("Expected one 384-dimensional MiniLM vector per input")
    for method, vectors in (("Keyword", []), ("Hybrid", passages)):
        with patch.dict(studio.docs, {"study": (rows, vectors)}, clear=True), patch.object(studio, "vector_index", None):
            for (kind, q, gold), vector in zip(cases, questions):
                with patch.object(studio, "vectors", return_value=[vector]) as embed:
                    hits = studio.query(dict(q=q, names=["study"], mode="search"))["hits"]
                    if vectors:
                        embed.assert_called_once_with([q])
                ids = [label for label, _ in hits]
                rank = ids.index(gold) + 1 if gold in ids else 0
                yield dict(method=method, group=kind, question=q, expected=gold,
                           rank=rank, retrieved=" ".join(ids))


if __name__ == "__main__":
    results = list(run())
    with Path("benchmark.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=results[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    print(f"Wrote {len(results)} results to benchmark.csv")
    data = dict(passages={f"P{i:02}": text for i, (text, *_) in enumerate(CASES, 1)},
                results=results)
    Path("benchmark.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
