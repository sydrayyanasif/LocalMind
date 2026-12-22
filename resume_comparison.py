"""Cross-resume answers computed separately for each selected source."""
import re
from contacts import contacts
from experience import duration, experience_answer
from profile_fields import field_answer, SECTION

PERSON = re.compile(r"^([A-Z][A-Z'-]+(?: [A-Z][A-Z'-]+){1,4})(?=\s+(?:[A-Z][a-z]+ )?\|)")


def compare(question, names, docs, prior):
    if len(names) < 2:
        return None
    q = " ".join(re.findall(r"[\w+#-]+", question.casefold()))
    last = prior[-1] if prior else {}
    previous = last.get("resume_basis")
    experience = re.fullmatch(
        r"(?:(?:which candidate has|who has|compare|show|their|the|most|more|less|least|work|total|years of) )+"
        r"experience(?: (?:including|excluding|with|without) internships?)?", q)
    follow = previous and re.fullmatch(
        r"(?:and |what about |how about )?(?:by how much|(?:including|excluding|with|without) (?:internships?|them))", q)
    project = re.fullmatch(r"(?:which (?:candidate|applicant|resume)|who) (?:worked on|built|created|lists|mentions) (.+)", q)
    detail = re.search(r"\b(emails?|e mail|phone|mobile|country|countries)\b", q)
    singular = re.search(r"\b(her|his|their)\b", q) and not re.search(r"\b(addresses|numbers|countries|emails|both|each)\b", q)
    if not (experience or follow or project or detail):
        return None
    if detail and not re.fullmatch(
            r"(?:(?:what|about|is|are|the|which|show|me|and|each|both|their|her|his|candidate|candidates|compare|list) )*"
            r"(?:emails?|e mail|phone|mobile|country|countries)(?: (?:addresses|address|number|numbers|no|id|is|listed|for|each|both|candidate|candidates|in|resumes))*", q):
        return None
    if detail and not singular and not re.search(r"\b(each|both|their|candidates|countries|compare|addresses|numbers)\b", q):
        return None
    if detail and detail[1].startswith("countr") and "their" in q and not last.get("resume_focus"):
        singular = False
    if singular and detail:
        focus = last.get("resume_focus")
        if focus not in names:
            return dict(answer="Which candidate do you mean? Select one resume or ask for both.", hits=[])
        names = [focus]
    if len(names) > 6:
        return dict(answer="Select up to six resumes to compare.", hits=[])
    basis = previous if follow else "including"
    if re.search(r"\b(excluding|without)\b", q):
        basis = "excluding"
    elif re.search(r"\b(including|with)\b", q):
        basis = "including"
    hits, lines, totals, identified = [], [], [], []

    def cite(hit):
        if hit not in hits:
            hits.append(hit)
        return f"[{hits.index(hit)+1}]"

    for name in names:
        rows, vectors = docs[name]
        if not rows:
            continue
        header = rows[0][:2]
        person = PERSON.match(header[1]) if "@" in header[1] else None
        title = person[1].title() if person else name
        if experience or follow:
            result = experience_answer("total experience", rows)
            if not result:
                lines.append(f"{name} has no verifiable employment date ranges.")
                continue
            count = result["months_by_basis"][basis]
            totals.append((count, title))
            text = "about " + duration(count)
        elif project:
            matches = [(label, body) for label, body, _ in rows
                       if SECTION.search(label.split(" / ")[-1])
                       and re.search(r"(?<!\w)" + re.escape(project[1]) + r"(?!\w)", body, re.I)]
            if not matches:
                continue
            term = re.search(re.escape(project[1]), matches[0][1], re.I)[0]
            text = f"lists {term} in the projects section"
            result = dict(hits=matches[:1])
        else:
            key = detail[1]
            group = [(rows, vectors)]
            if key.startswith("countr"):
                result = field_answer("country", group)
            else:
                result = contacts("email" if "mail" in key else "phone", group)
            if not result["hits"]:
                lines.append(f"{name} has no verified {key} in the extracted text.")
                continue
            text = re.sub(r"\s*\[\d+\]", "", result["answer"])
        identified.append(name)
        refs = ([header] if person else []) + result["hits"]
        lines.append(f"{title} - {text} " + " ".join(cite(hit) for hit in dict.fromkeys(refs)))
    if not lines:
        return dict(answer="I couldn't verify a match in the selected project sections.", hits=[])
    answer = dict(hits=hits, evidence_ids=list(range(1, len(hits)+1)))
    if len(identified) == 1 and (project or detail):
        answer["resume_focus"] = identified[0]
    if experience or follow:
        answer["resume_basis"] = basis
        lines.insert(0, f"These estimates count overlapping months once, {basis} internships.")
        if len(totals) == len(names) == 2:
            (low, _), (high, leader) = sorted(totals)
            difference = (f"{leader} has about {duration(high-low)} more experience based on the listed dates."
                          if high != low else "Both have the same number of dated months.")
            if follow and "by how much" in q:
                lines = [difference + " " + " ".join(f"[{i}]" for i in answer["evidence_ids"])]
            else:
                lines.append(difference)
        elif len(totals) < len(names):
            lines.append("I can't rank all candidates from these dates.")
    return dict(answer="\n".join(lines), **answer)
