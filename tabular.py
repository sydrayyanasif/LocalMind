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
    if re.search(r"\b(why|if|projected|forecast|cause|profit|average|sum|total|compare)\b", q) or (re.search(r"\bwould\b", q) and not re.search(r"\bneed\b", q)):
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


def aggregate(question, rows):
    """Calculate only over complete, uniquely keyed rows from one matching sheet."""
    q = question.casefold()
    total = bool(re.search(r"\b(total|sum|combined|altogether)\b", q))
    ratio = total and bool(re.search(r"percent|%", q)) and bool(re.search(r"\b(target|goal|quota)\b", q))
    compare = bool(re.search(r"\b(which|compare|both|highest|lowest|better|more|less)\b", q)
                   and re.search(r"\b(targets?|goals?|quotas?)\b", q))
    if not (total or compare) or re.search(
            r"\b(cost|profit|revenue|why|forecast|projected|average|if|would|could|excluding|except)\b", q):
        return None
    groups = {}
    for label, body, _ in rows:
        sheet = label.rpartition(" row ")[0]
        groups.setdefault(sheet, []).append((label, body))
    matches = []
    for sheet, entries in groups.items():
        title = sheet.partition(" / ")[2].casefold()
        measures = [record(*entry) for entry in entries if ": " in entry[1]]
        if not measures or not any(measures):
            continue
        key = next(r.key for r in measures if r)
        named = [r for r in measures if r and re.search(r"(?<!\w)"+re.escape(r.name.casefold())+r"(?!\w)", q)]
        singular = title[:-3] + "y" if title.endswith("ies") else title.removesuffix("s")
        if total and not re.search(r"\b(?:"+re.escape(title)+"|"+re.escape(singular)+r")\b|\bactuals?\b", q):
            continue
        if not (named or re.search(r"\b"+re.escape(key)+r"s?\b|\b(all|both|combined|total|highest|lowest)\b", q)):
            continue
        if (any(not r or r.key != key for r in measures)
                or len({r.name.casefold() for r in measures}) != len(measures)
                or any(r.name.casefold() in {"total","subtotal","grand total"} for r in measures)):
            return dict(answer="I can't combine these rows reliably. Check for missing values, duplicate names or totals.", hits=[])
        matches.append(named or measures)
    if not matches:
        return None
    if len(matches) != 1:
        return dict(answer="Which spreadsheet or sheet should I use for that comparison?", hits=[])
    records = matches[0]
    if len(records) > 12 or ("both" in q and len(records) != 2):
        return dict(answer="Please specify the rows to include in this calculation.", hits=[])
    if total:
        if ratio:
            target = sum(r.target for r in records)
            actual = sum(r.actual for r in records)
            if not target:
                return dict(answer="A combined percentage isn't defined for a zero target.", hits=[])
            refs = " ".join(f"[{i}]" for i in range(1, len(records)+1))
            return dict(answer=f"The combined actual is {fmt(actual)} against a target of {fmt(target)}, or {fmt(100*actual/target)}% ({fmt(actual)} / {fmt(target)} x 100). {refs}", hits=[r.hit for r in records], evidence_ids=list(range(1,len(records)+1)))
        field = "target" if re.search(r"\b(targets?|goals?|quotas?)\b", q) else "actual"
        amounts = [getattr(r, field) for r in records]
        parts = [f"{r.name} {fmt(value)} [{i}]" for i,(r,value) in enumerate(zip(records,amounts), 1)]
        answer = f"The {field} total is {fmt(sum(amounts))}. " + " + ".join(parts) + "."
    else:
        if len(records) < 2:
            return None
        if any(not r.target for r in records):
            return dict(answer="A target is zero, so I can't compare percentages for all rows.", hits=[])
        relative = bool(re.search(r"percent|%|relative|proportion", q))
        def score(r):
            return (r.actual-r.target) / r.target if relative else r.actual-r.target
        ranked = sorted(records, key=score, reverse=not re.search(r"\b(lowest|least|less)\b", q))
        lines = []
        for i, r in enumerate(records, 1):
            delta = r.actual-r.target
            diff = fmt(abs(100*score(r)))+"%" if relative else fmt(abs(delta))
            detail = f"{diff} {'above' if delta>0 else 'below'} target" if delta else "exactly on target"
            lines.append(f"{r.name} reached {fmt(100*r.actual/r.target)}% ({detail}) [{i}].")
        if score(ranked[0]) != score(ranked[1]):
            lines.insert(0, f"{ranked[0].name} has the {'lowest' if score(ranked[0]) < score(ranked[1]) else 'highest'} "
                         f"{'percentage' if relative else 'absolute-unit'} result against target.")
        answer = " ".join(lines)
    return dict(answer=answer, hits=[r.hit for r in records], evidence_ids=list(range(1,len(records)+1)))
