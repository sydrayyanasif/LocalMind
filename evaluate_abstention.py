"""Offline retrieval diagnostic. No provider calls or changes to the app."""
from collections import Counter
import csv
from pathlib import Path
import app

# Each scene defines an answerable question, the IDs that support it, and
# a distractor that should be refused. Contradictions require both citations.
CALIBRATION = [
    (["Oak permits last seven days.", "Elm permits last nine days."],
     "How long do Oak permits last?", {0}, "How much do Oak permits cost?"),
    (["East office closes at five.", "East office closes at six."],
     "When does the East office close?", {0, 1}, "Does the East office have parking?"),
]
EVALUATION = [
    (["Robin passes cover rail travel.", "Raven passes cover ferry travel."],
     "What travel do Robin passes cover?", {0}, "What does a Robin pass cost?"),
    (["Port entry opens at noon.", "Port entry opens at nine."],
     "When does port entry open?", {0, 1}, "Is port entry free?"),
    (["Pine accepts returns for 30 days.", "Palm accepts returns for 45 days."],
     "How many days does Palm accept returns?", {1}, "Who handles Palm returns?"),
    (["South dispatch sent 80 items.", "South dispatch sent 90 items."],
     "How many items did South dispatch send?", {0, 1}, "Who runs South dispatch?"),
]


def evaluate(scenes, threshold):
    counts = Counter()
    for texts, positive, gold, absent in scenes:
        passages = [(i, text, app.terms(text)) for i, text in enumerate(texts)]
        for question, target in [(positive, gold), (absent, set())]:
            words = set(app.terms(question))
            kept = {i for i, _ in app.search(question, passages)
                    if len(words.intersection(passages[i][2])) >= threshold * len(words)}
            if target:
                counts["covered"] += target <= kept
                counts["supported_sources"] += len(kept & target)
                counts["returned_sources"] += len(kept)
            else:
                counts["abstained"] += not kept
    return counts


def calibrate():
    def quality(t):
        c = evaluate(CALIBRATION, t)
        return c["covered"] + c["abstained"]
    return max((0, .25, .5, .75, 1), key=quality)


def main():
    with Path(__file__).with_name("benchmark.csv").open(encoding="utf8") as f:
        saved = list(csv.DictReader(f))
    for method in ["Keyword", "Hybrid"]:
        rows = [r for r in saved if r["method"] == method and r["group"] == "Absent"]
        print(method, "no-hit count", sum(not r["retrieved"] for r in rows), "/", len(rows))
    for t in [0, calibrate()]:
        c = evaluate(EVALUATION, t)
        print(f"Lexical gate {t:g} | complete support {c['covered']}/{len(EVALUATION)} | "
              f"no-answer accuracy {c['abstained']}/{len(EVALUATION)} | "
              f"relevant returned sources on answerable queries "
              f"{c['supported_sources']}/{c['returned_sources']}")


if __name__ == "__main__":
    main()
