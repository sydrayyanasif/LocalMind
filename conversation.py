"""Conversation helpers. Re-read evidence rather than treating earlier prose as data."""
import re
from decimal import Decimal
from experience import SPAN

FOLLOW = re.compile(
    r"^(?:(?:and|so|ok|okay|then|but) )*(?:by how much|how much short|what was the gap|"
    r"(?:what|how much) (?:percentage|percent)(?: of the target)?(?: was that| is that)?|"
    r"(?:as|in) (?:a )?(?:percentage|percent|percentage terms)|"
    r"what about (?:as )?a percentage|how did you calculate that|show (?:your |the )?math|"
    r"why|why is that|how do you know|what does that mean|can you explain that|"
    r"are you sure|tell me more|what about that|explain that|say that more simply)$", re.I)


def short_followup(q):
    return FOLLOW.fullmatch(q.lower().strip(" ?!.,").replace(",", ""))


def proof_request(question):
    return re.fullmatch(r"(?:how do you know|are you sure|where (?:does it say|did you get|is) that|"
                        r"(?:show|give)(?: me)? (?:the |your )?(?:source|proof|evidence|exact wording|quote))",
                        question.strip(" .?!"), re.I)


def previous_evidence(previous, rows):
    """Use cited passages only. Old single-passage turns may lack explicit metadata."""
    hits = [tuple(hit) for hit in previous.get("hits", [])]
    cited = previous.get("evidence_ids")
    if cited is None:
        cited = [int(i) for i in re.findall(r"\[(\d{1,6})\]", previous.get("answer", ""))]
        if not cited and len(hits) == 1:
            cited = [1]
    wanted = [hits[i-1] for i in cited if type(i) is int and 1 <= i <= len(hits)]
    if not wanted:
        return []
    lookup = set(wanted)
    valid = {(label, body) for label, body, _ in rows if (label, body) in lookup}
    return list(dict.fromkeys(hit for hit in wanted if hit in valid))


def proof(question, previous, rows):
    hits = previous_evidence(previous, rows)
    if not hits:
        return dict(answer="I don't have a current source for that claim.", hits=[])
    lines = [f"\u201c{body}\u201d [{i}]" for i, (_,body) in enumerate(hits, 1)]
    return dict(answer="Here's the original wording.\n\n" + "\n\n".join(lines), hits=hits,
                evidence_ids=list(range(1, len(hits)+1)))


NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
TARGET = re.compile(
    rf"(?:^|(?<=[.!?])\s+)(?:The )?(?:target|goal) was ({NUMBER}) ([a-z]+)\.\s+"
    rf"Actual \2 (?:were|was|totaled) ({NUMBER})(?=\.($|\s)|$)", re.I)
CHANGE = re.compile(
    rf"(?:^|(?<=[.!?])\s+)([a-z][a-z -]{{1,45}}?) (fell|rose|increased|decreased|dropped|grew|went|changed) "
    rf"from ({NUMBER}) to ({NUMBER}) (minutes?|hours?|days?|seconds?|users?|orders?|visitors?|tickets?|units?|dollars?)\b"
    r"(?=\.($|\s)|$| (?:after|during|in|over) )", re.I)


def fmt(n):
    return f"{n:,.2f}".rstrip("0").rstrip(".")


def metric_answer(question, hits, prior):
    q = question.lower()
    follow = short_followup(q) and prior and prior[-1].get("metric")
    if follow and re.search(r"\b(why|meaning|explain|more|simpler|simply)\b", q):
        return None
    if follow and re.search(r"\btarget\b", q) and follow[0] != "target":
        return None
    if re.search(r"\b(why|cause\w*|predict\w*|if|forecast\w*|because|would|could|should|cost|save|budget)\b", q):
        return None
    candidates = []
    for hit in hits:
        if re.search(r"\b(?:correction|revised|superseded|erratum|hypothetical|example only)\b", hit[1], re.I):
            continue
        for kind, pattern in (("target", TARGET), ("change", CHANGE)):
            for m in pattern.finditer(hit[1]):
                subject = m[2] if kind == "target" else m[1]
                if follow:
                    if [kind, subject] != follow or list(hit) not in [list(h) for h in prior[-1]["hits"]]:
                        continue
                elif kind == "target":
                    if not re.search(r"\b(target|goal|actual|reach|meet|miss|shortfall)\b", q):
                        continue
                    if not re.search(r"\b" + re.escape(subject.lower().removesuffix("s")) + r"s?\b", q):
                        continue
                elif not (re.search(r"\b(change|fall|drop|rise|increase|decrease|much|percentage|percent)\b", q)
                          and subject.lower() in q):
                    continue
                candidates.append((kind, subject, m, hit))
    if len(candidates) != 1:
        return None
    kind, subject, m, hit = candidates[0]
    a, b = (Decimal(s.replace(",", "")) for s in ((m[1], m[3]) if kind == "target" else (m[3], m[4])))
    if max(a,b) >= 10**15:
        return None
    gap = abs(a-b)
    percent = re.search(r"percent|%|calculate|math", q)
    if kind == "target":
        answer = f"There were {fmt(b)} {subject} against a target of {fmt(a)}."
        if percent and a:
            short = bool(re.search(r"short|below|miss|gap|above|exceed", q))
            numerator = gap if short else b
            noun = "The gap was" if short else "The actual count reached"
            answer = f"{noun} {fmt(100*numerator/a)}% of the target ({fmt(numerator)} / {fmt(a)} x 100)."
            if follow and not short and b < a:
                answer += f" The shortfall was {fmt(100*gap/a)}%."
        elif gap:
            direction = "short of" if b < a else "above"
            if follow:
                answer = f"{fmt(gap)} {subject} {direction} the target ({fmt(max(a,b))} - {fmt(min(a,b))})."
            else:
                answer += f" That's {fmt(gap)} {direction} the target."
        else:
            answer += " That matches the target exactly."
    else:
        if re.search(r"\b(?:not|never|may|might|projected|expected|estimated|if|would|could)\b", subject, re.I):
            return None
        direction = "decrease" if b < a else "increase"
        answer = f"{subject} went from {fmt(a)} to {fmt(b)} {m[5]}."
        if gap:
            unit = m[5].removesuffix("s")
            answer += f" That's a {fmt(gap)}-{unit} {direction}."
            if percent and a:
                answer = (f"That's a {fmt(100*gap/a)}% {direction}. "
                          f"I divided the change of {fmt(gap)} {m[5]} by the starting value of {fmt(a)}.")
    if percent and not a:
        answer += " I can't calculate a percentage with a zero baseline."
    return dict(answer=answer+" [1]", hits=[hit], metric=[kind,subject])


def project_summary(body):
    span = SPAN.search(body)
    if not span:
        return None
    name = re.sub(r"^projects?\s+", "", body[:span.start()].strip(), flags=re.I)
    detail = body[span.end():].strip(" -")
    match = re.fullmatch(r"(?:Built|Created|Developed) (an? [^.!?]+)\.?", detail)
    if name and match and len(name) < 90 and not re.search(
            r"\b(?:planned|proposed|potential|hypothetical|example|not|never)\b", name, re.I):
        detail = re.sub(r"\busing\b", "built with", match[1], count=1)
        return f"{name} was {detail}."
    return None


def missing(question):
    q = question.lower()
    if re.search(r"\b(sav(?:e|ed|ings)|cost|price|budget|revenue|profit)\b", q):
        return "I couldn't find a figure for that. I wouldn't treat a missing amount as zero."
    if re.search(r"\b(why|purpose|reason|motive|motivation)\b", q):
        return "I couldn't find a stated reason. I'd be guessing if I gave you one."
    if re.search(r"\b(how many|how much|number of)\b", q):
        return "I couldn't find a number for that in the parts I checked."
    if re.search(r"\b(cause\w*|led to|because|prove\w*)\b", q):
        return "I can't establish cause and effect from what I found."
    if re.search(r"^(did|is|was|were|are|has|have|can)\b", q):
        return "I can't confirm that either way from what I found."
    return "I couldn't verify that from the retrieved passages."


def phrase(question, text):
    """Turn complete, explicit statements into short answers; preserve uncertain wording."""
    q = question.lower()
    if re.search(r"\b(cause\w*|prove\w*|led to|responsible for)\b", q):
        denial = re.search(r"\bNo causal (?:link|conclusion|relationship) was established\.", text, re.I)
        if denial:
            return "We can't conclude that. " + denial[0]
    if re.search(r"\b(approved|approval|begin|began|start|started)\b", q):
        correction = re.search(r"(?:^|(?<=[.!?]) )([^.!?]{1,100} was proposed but not approved\.)", text, re.I)
        if correction:
            return correction[1]
    if "why" in q:
        choice = re.search(r"(?:^|(?<=[.!?]) |(?<=[A-Z]) )We (?:chose|selected) ([\w.+-]+) because ([^.!?]+)\.$", text)
        if choice and choice[1].casefold() in q:
            return f"They chose {choice[1]} because {choice[2]}."
    project = project_summary(text)
    if project:
        return project
    if re.match(r"^(We |I |Our |My |[A-Z][A-Z ]{4,})", text) or not text.endswith((".", "!", "?")):
        return f'The source says \u201c{text}\u201d'
    return text


def response(question, selected, partial=False, related=False, hits=()):
    evidence = " ".join(body for _,body in selected)
    q = question.lower()
    reason = re.search(r"\b(why|purpose|motivation|reason|rationale|objective|goal)\b", q)
    explicit = re.search(r"\b(because|due to|so that|in order to|aims?|aimed|goals?|purposes?|"
                         r"objectives?|reasons?|rationale|motivated|intended|designed to|"
                         r"built to|created to|chosen for|selected for)\b", evidence, re.I)
    sources = {i: hits[i-1][0].partition(" / ")[0] for i, _ in selected} if hits else {}
    attribute = len(set(sources.values())) > 1
    lines = []
    for i, body in selected:
        prefix = f"{sources[i]} \u2014 " if attribute else ""
        lines.append(f"{prefix}{phrase(question, body)} [{i}]")
    if reason and not explicit:
        lines.append("The passage doesn't give a reason for the choice." if "why" in q and
                     re.search(r"\b(cho[os]e|choose|chosen|selected|pick|picked)\b", q)
                     else "The passage doesn't give an explicit purpose." if "purpose" in q
                     else "The passage doesn't give a reason, so I can't say why.")
    elif partial:
        lines.append("That's the part I can verify. The rest isn't clear from these passages.")
    elif related and not any("proposed but not approved" in s.lower() or "can't conclude" in s for s in lines):
        lines.insert(0, "Here's the closest evidence I found.")
    return "\n\n".join(lines)
