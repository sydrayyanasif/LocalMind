"""Conservative, source-attributed comparisons of explicitly stated durations."""
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import re

from conversation import fmt, previous_evidence

# Calendar months and days are intentionally different dimensions.
UNITS = {"second": ("clock", 1), "minute": ("clock", 60), "hour": ("clock", 3600),
         "day": ("days", 1), "week": ("days", 7), "month": ("calendar", 1),
         "year": ("calendar", 12)}
UNIT = r"(?P<unit>" + "|".join(UNITS) + r")s?"
VALUE = r"(?P<number>\d{1,9}(?:\.\d{1,4})?)[ -]" + UNIT
FIELD = r"(?P<field>[a-z][\w]*(?: [a-z][\w]*){0,3})"
OWNER = r"(?P<owner>[A-Z][\w-]*(?: [A-Z][\w-]*){0,2})"
PATTERNS = [
    re.compile(OWNER + r" (?:offers|includes|provides|has) (?:an? )?" + VALUE + " " + FIELD, re.I),
    re.compile(r"(?:" + OWNER + r"['\u2019]s |the )?" + FIELD +
               r"(?: is | lasts | takes |: )" + VALUE, re.I),
]
UNCERTAIN = re.compile(r"\b(may|could|not|no|might|estimated|proposed|planned|if|forecast|"
                       r"example|expected|would|maximum|minimum|approximate)\b", re.I)


@dataclass(frozen=True)
class Fact:
    subject: str
    field: str
    value: Decimal
    unit: str
    hit: tuple


def facts(rows):
    for label, body, _ in rows:
        name = label.partition(" / ")[0]
        if name.lower().endswith((".xlsx", ".xls")):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+|\n", body):
            text = sentence.strip().rstrip(".")
            if len(text) > 180 or UNCERTAIN.search(text):
                continue
            for pattern in PATTERNS:
                match = pattern.fullmatch(text)
                if match:
                    yield Fact((match["owner"] or Path(name).stem).casefold(),
                               match["field"].casefold(), Decimal(match["number"]),
                               match["unit"].casefold(), (label, body))
                    break


def amount(n, unit):
    return f"{fmt(n)} {unit}" + ("" if n == 1 else "s")


def compare(question, rows, previous):
    q = question.casefold().strip(" ?!.")
    prior = previous.get("comparison")
    follow = prior and re.fullmatch(
        r"(?:(?:and|so|but) )?(?:by how much|what(?:'s| is) the (?:gap|difference)|"
        r"which (?:one|figure|value|source|document).*|which is (?:right|correct)|"
        r"how much (?:longer|shorter|faster|slower).*|do they agree)", q)
    if not follow and not re.search(
            r"\b(compare|longer|shorter|faster|slower|longest|shortest|fastest|slowest|"
            r"agree|disagree|conflict\w*|differ\w*|versus|vs|both|what about|how about)\b", q):
        return None
    if re.search(r"\b(why|hypothetical|assuming|if|would|could|should we buy)\b", q):
        return None
    if follow and re.search(r"\b(?:warranty|response time|delivery time|lead time|duration)\b", q) and prior not in q:
        follow = False
    if follow:
        hits = previous_evidence(previous, rows)
        items = [f for f in facts((n,b,None) for n,b in hits) if f.field == prior]
    else:
        items = [f for f in facts(rows) if re.search(r"\b"+re.escape(f.field)+r"\b", q)
                 or (f.field == "response time" and re.search(r"\brespond(?:ed|s)?\b", q))]
        mentioned = {f.subject for f in items if re.search(r"(?<!\w)"+re.escape(f.subject)+r"(?!\w)", q)}
        if mentioned:
            items = [f for f in items if f.subject in mentioned]
    items = list(dict.fromkeys(items))
    if len({f.hit[0].partition(" / ")[0] for f in items}) < 2 or len({f.field for f in items}) != 1:
        return None
    if len(items) > 6:
        return dict(answer="I found several entries. Which two files should I compare?", hits=[])
    field = items[0].field
    if follow and ((re.search(r"\b(faster|slower|responds?)\b", q) and
                    not re.search(r"time|delay|latency|speed", field)) or
                   re.search(r"\b(won|profit|price|cost|better|best)\b", q)):
        return None
    lines = []
    values = {}
    for i, f in enumerate(items, 1):
        source = f.hit[0].partition(" / ")[0]
        lines.append(f"{source} lists {amount(f.value, f.unit)} for {field} [{i}].")
        dim, scale = UNITS[f.unit]
        values.setdefault(f.subject, set()).add((dim, f.value * scale))
    if len({UNITS[f.unit][0] for f in items}) > 1:
        lines.append("These use different time units that I can't convert exactly without dates.")
    elif any(len(v) > 1 for v in values.values()):
        lines.append("The figures disagree. I can't tell which one applies without a date or an authoritative version.")
    elif len(items) == 2:
        a, b = items
        unit = min((a.unit,b.unit), key=lambda u: UNITS[u][1])
        delta = (a.value*UNITS[a.unit][1] - b.value*UNITS[b.unit][1]) / UNITS[unit][1]
        if not delta:
            lines.append("The two figures match [1] [2].")
        else:
            shorter = bool(re.search(r"\b(faster|fastest|shorter|shortest|less)\b", q))
            if field.endswith(("time", "latency", "delay")) and not re.search(r"\b(longer|slower|longest|slowest)\b", q):
                shorter = True
            winner = a if (delta < 0) == shorter else b
            direction = "shorter" if shorter else "longer"
            if follow and q.removeprefix("and ").removeprefix("so ") == "by how much":
                work = ""
                if a.unit == b.unit:
                    work = f" ({fmt(max(a.value, b.value))} - {fmt(min(a.value, b.value))})"
                lines = [f"The difference is {amount(abs(delta), unit)}{work} [1] [2]."]
            else:
                lines.append(f"{winner.hit[0].partition(' / ')[0]} lists the {direction} {field} "
                             f"for {winner.subject.title()} by {amount(abs(delta), unit)} [1] [2].")
    return dict(answer=" ".join(lines), hits=[f.hit for f in items],
                evidence_ids=list(range(1, len(items)+1)), comparison=field)
