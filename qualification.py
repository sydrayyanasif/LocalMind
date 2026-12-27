"""Evaluate explicitly stated response-time and target thresholds."""
import re
from decimal import Decimal
import comparisons
import tabular
from conversation import fmt

RULE = re.compile(r"(?:^|(?<=[.!?])\s+)qualification requires at least (\d+(?:\.\d+)?)% of target and a response time of at most (\d+(?:\.\d+)?) (hours?|minutes?)(?=\.(?:\s|$)|$)", re.I)


def answer(question, rows, previous):
    q = question.casefold()
    prior = previous.get("qualification")
    if not (re.search(r"\bqualif(?:y|ies|ied)\b", q) or (prior and re.search(r"\b(original rules|what about|how about)\b", q))):
        return None
    if re.search(r"\b(contract|win|winner|awarded)\b", q):
        return None
    rules = [(m, (label, body)) for label, body, _ in rows for m in RULE.finditer(body)]
    sheet_rows = [(label, body) for label, body, _ in rows if label.partition(" / ")[0].lower().endswith((".xlsx", ".xls")) and ": " in body]
    parsed = [tabular.record(label, body) for label, body in sheet_rows]
    if any(r is None for r in parsed):
        return dict(answer="I can't evaluate qualification reliably because a spreadsheet row is incomplete or ambiguous.", hits=[])
    records = parsed
    facts = [f for f in comparisons.facts(rows) if f.field == "response time"]
    if len(rules) != 1 or not records or not facts:
        return None
    m, rule_hit = rules[0]
    threshold, limit = Decimal(m[1]), Decimal(m[2])
    unit = m[3].lower().rstrip("s")
    hypothetical = re.search(r"\bif\b", q)
    if hypothetical:
        scenario = re.search(r"response time limit (?:was|were|is) (\d+(?:\.\d+)?) (hours?|minutes?)", q)
        if not scenario or scenario[2].rstrip('s') != unit:
            return None
        limit = Decimal(scenario[1])
    if len({r.sheet for r in records}) != 1 or len({r.name.casefold() for r in records}) != len(records):
        return None
    named = [r for r in records if re.search(r"(?<!\w)"+re.escape(r.name.casefold())+r"(?!\w)", q)]
    if len(named) > 1 and len(named) != len(records):
        return None
    selected = named or records
    hits, lines = [], []
    def cite(hit):
        if hit not in hits:
            hits.append(hit)
        return f"[{hits.index(hit)+1}]"
    for r in selected:
        matches = [f for f in facts if f.subject == r.name.casefold() and f.unit == unit]
        if len(matches) != 1 or not r.target:
            return dict(answer=f"I can't verify the response time and target for {r.name} unambiguously.", hits=[])
        f = matches[0]
        percent = r.actual * 100 / r.target
        status = "qualifies" if percent >= threshold and f.value <= limit else "does not qualify"
        lines.append(f"{r.name} {status}: {fmt(percent)}% of target {cite(r.hit)} and {fmt(f.value)} {unit}s {cite(f.hit)}; the rule requires at least {fmt(threshold)}% and at most {fmt(limit)} {unit}s {cite(rule_hit)}.")
    if hypothetical:
        lines.insert(0, "In this hypothetical scenario, the response time limit changes.")
    return dict(answer="\n".join(lines), hits=hits, evidence_ids=list(range(1,len(hits)+1)), qualification=True)
