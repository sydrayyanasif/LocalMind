"""Answer actual-versus-target questions from unambiguous spreadsheet rows."""
from dataclasses import dataclass
from decimal import Decimal
import re

from conversation import NUMBER, fmt, short_followup


@dataclass(frozen=True)
class Record:
    sheet: str
    key: str
    name: str
    target: Decimal
    actual: Decimal
    hit: tuple


def record(label, body):
    sheet, sep, index = label.rpartition(" row ")
    if not sep or not index.isdigit() or not sheet.lower().partition(" / ")[0].endswith((".xlsx", ".xls")):
        return None
    fields = {}
    for pair in body.split(" | "):
        header, sep, value = pair.partition(": ")
        key = header.strip().casefold()
        if not sep or not key or key in fields or not value.strip():
            return None
        fields[key] = value.strip()
    # Never guess which columns or units to combine. The two measures must
    # belong to the same record with exactly one identifying dimension.
    if len(fields) != 3 or "actual" not in fields:
        return None
    target_keys = fields.keys() & {"target", "goal", "quota"}
    if len(target_keys) != 1:
        return None
    target, actual = fields.pop(target_keys.pop()), fields.pop("actual")
    if not all(re.fullmatch(NUMBER, v) and len(v) <= 18 for v in (target, actual)):
        return None
    key, name = fields.popitem()
    def convert(v):
        return Decimal(v.replace(",", ""))
    return Record(sheet, key, name, convert(target), convert(actual), (label, body))


def answer(question, rows, previous):
    q = question.strip(" ?.!,").casefold()
    scope = previous.get("table")
    follow = scope and short_followup(q) and re.search(r"percent|how much|math|calculate|gap|short", q)
    switch = scope and not follow and re.fullmatch(r"(?:what about|how about|and) (.+)", q)
    if not (follow or switch or re.search(r"\b(target|actual|quota|goal|shortfall)\b", q)):
        return None
    if re.search(r"\b(why|if|would|projected|forecast|cause|profit|average|sum|total|compare)\b", q):
        return None
    anchor = None
    matches = []
    for label, body, _ in rows:
        row = record(label, body)
        if not row:
            continue
        if follow or switch:
            if [row.sheet, row.key] != scope[:2]:
                continue
            if list(row.hit) in previous["hits"] or row.hit in previous["hits"]:
                anchor = row
            if (follow and row.name == scope[2]) or (switch and row.name.casefold() == switch[1]):
                matches.append(row)
        elif re.search(r"(?<!\w)" + re.escape(row.name.casefold()) + r"(?!\w)", q):
            matches.append(row)
    if (follow or switch) and not anchor:
        return dict(answer="That spreadsheet row has changed. Which row should I use now?", hits=[])
    if len(matches) > 1:
        return dict(answer="More than one row matches. Which sheet and row do you mean?", hits=[])
    if not matches:
        return None
    row = matches[0]
    a, b = row.target, row.actual
    percent = scope[3] if switch else bool(re.search(r"percent|%", q))
    gap = abs(a-b)
    text = f"{row.name} recorded {fmt(b)} against a target of {fmt(a)}."
    if percent:
        if not a:
            text += " A percentage isn't defined for a zero target."
        else:
            text = f"{row.name} reached {fmt(100*b/a)}% of target ({fmt(b)} / {fmt(a)} x 100)."
            if gap:
                text += f" That's {fmt(100*gap/a)}% {'below' if b < a else 'above'} target."
    elif gap:
        text += f" That's {fmt(gap)} {'short of' if b < a else 'above'} the target."
    else:
        text += " That matches the target exactly."
    return dict(answer=text+" [1]", hits=[row.hit], table=[row.sheet, row.key, row.name, percent])
