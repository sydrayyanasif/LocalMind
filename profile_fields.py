"""Resolve short resume questions against the correct sections."""
from pathlib import Path
import re
from experience import SPAN, month_index, duration
from conversation import project_summary

COUNTRIES = Path(__file__).with_name("countries.txt").read_text(encoding="utf-8-sig").splitlines()
COUNTRIES.extend(["USA","U.S.A.","UK","UAE","South Korea","Vietnam","Turkey"])
COUNTRY = re.compile(r"(?<!\w)(?:"+"|".join(map(re.escape, sorted(COUNTRIES,key=len,reverse=True)))+r")(?!\w)",re.I)
LOCATION = re.compile(r"\b(?:where (?:does |do |is )?(?:he|she|they|i|the candidate|the applicant) (?:live|lives|reside|stay|based|located)|(?:his |her |their |my )?(?:home address|residence|location|country)(?: of residence)?)$")
PROJECT = re.compile(r"(?:(?:list|show|tell|me|about|all|my|the|his|her|their|please|what|are|is|which|these|candidate|s|describe|give) )*(?:live )?projects?(?: (?:list|details|in this resume|has he done|has she done|did (?:he|she|they|the candidate) (?:build|create|complete|work on)))?")
SECTION = re.compile(r"\bprojects?\b",re.I)


def field_answer(question, groups, search=False):
    q = " ".join(re.findall(r"\w+",question.casefold()))
    if not groups:
        return None
    if re.fullmatch(r"(?:(?:what|is|was|the|his|her|their|my|candidate|s|current|annual|monthly) )*(?:salary|ctc|pay|compensation)", q):
        if not any(re.search(r"\b(?:salary|salaries|ctc|pay|paid|compensation|package|lpa|wages?|stipend|earnings|income|remuneration)\b", body, re.I)
                   for rows, _ in groups for _, body, _ in rows):
            return dict(answer="I couldn't find salary information in the selected documents.", hits=[])
    project = PROJECT.fullmatch(q)
    short = re.sub(r"^(?:(?:no|okay|ok|just|please|tell|me|about|what|is|the|only|which|show|give) )+", "", q)
    location = LOCATION.fullmatch(short) or re.fullmatch(r"(?:what|which) country (?:does|do) (?:he|she|they) live in",q)
    age = re.fullmatch(r"(?:(?:please|what|is|the|his|her|my|their|candidate|s|tell|me) )*(?:age|how old (?:is he|is she|am i|are they|is the candidate))",q)
    if not (project or location or age):
        return None
    if len(groups)>1 and not project and not search:
        return dict(answer="Which person do you mean? Select one resume in Sources and ask again.",hits=[])
    hits, lines = [], []
    for rows,_ in groups:
        if not rows:
            continue
        if project:
            sections = [r for r in rows if SECTION.search(r[0].split(" / ")[-1])]
            if not sections:
                sections = [r for r in rows if re.match(r"^(?:personal |academic |live )?projects?\b", r[1], re.I)]
            for label,body,_ in sections:
                if len(hits)>=10:
                    break
                title = re.sub(r"^projects?\s*[:\-]?\s*","",body,flags=re.I)
                date = SPAN.search(title)
                if date and date.start()>0:
                    title=title[:date.start()].strip()
                else:
                    title=title[:160]+("..." if len(title)>160 else "")
                if title:
                    hits.append((label,body))
                    lines.append(f"{title} [{len(hits)}]")
        elif location:
            # Do not derive a residence from employers, schools or project locations.
            for i,(label,body,_) in enumerate(rows):
                field=re.search(r"\b(?:country(?: of residence)?|residence|home address|current location|location)\s*:\s*([^|;]{1,90})",body,re.I)
                if field:
                    region=field[1]
                elif i==0 and ("@" in body[:400] or "|" in body[:150]):
                    region=re.split(r"\||\+|\b\S+@",body[:150])[0]
                    if not COUNTRY.search(region):
                        region=" ".join(part.strip() for part in body[:180].split("|")[1:] if COUNTRY.fullmatch(part.strip()))
                else:
                    continue
                match=COUNTRY.search(region)
                if match:
                    hits.append((label,body))
                    lines.append(f"{match[0]} [{len(hits)}]" if "country" in q else
                                 f"The resume lists {match[0]} [{len(hits)}]. This does not confirm a current home address.")
                    break
        else:
            for label,body,_ in rows:
                match=re.search(r"\bage\s*[:=-]\s*(\d{1,3})\b",body,re.I)
                dob=re.search(r"\b(?:date of birth|dob|birth date)\s*[:=-]\s*\S+",body,re.I)
                if match or dob:
                    hits.append((label,body))
                    lines.append(f"Listed age: {match[1]} [{len(hits)}]" if match else
                                 f"A birth date is listed [{len(hits)}]. Check the date format before calculating age.")
                    break
    if not hits:
        message = ("No project entries found." if project else
                   "I couldn't verify a country from the selected contact details." if location else
                   "No explicit age or labeled birth date found. Education and job dates cannot establish age.")
        return dict(answer=message,hits=[])
    result = dict(answer="Matching passages" if search else "\n".join(lines),hits=hits)
    if project:
        result["project_focus"] = None
    return result


ORDINAL = {"first":0, "second":1, "third":2, "fourth":3, "fifth":4, "last":-1}


def project_question(question, rows, previous):
    """Resolve references in the displayed order, reading evidence from the current file."""
    q = " ".join(question.casefold().strip(" ?.!").split())
    lookup = re.fullmatch(r"which projects? (?:used|uses|use|involved|mentions?) ([\w+#.-]+)", q)
    if not lookup and "project_focus" not in previous:
        return None
    listing = field_answer("projects", [(rows, [])])
    hits = listing["hits"]
    if not hits:
        return None
    if lookup:
        term = lookup[1]
        matches = [(label, body) for label, body, _ in rows
                   if (SECTION.search(label.split(" / ")[-1]) or (label, body) in hits)
                   and re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", body, re.I)]
        if not matches:
            return dict(answer=f"I couldn't find a mention of {term} in the project entries.", hits=[])
        return dict(answer="\n".join(f"{body} [{i}]" for i, (_, body) in enumerate(matches, 1)), hits=matches)

    ordinal = re.search(r"\b(first|second|third|fourth|fifth|last) (?:one|project)\b", q)
    if not ordinal and not re.search(r"\b(it|that one|this one|that project|this project)\b", q):
        return None
    index = ORDINAL[ordinal[1]] if ordinal else previous["project_focus"]
    if index is None:
        if len(hits) != 1:
            return dict(answer="Which project do you mean? Give its title or position in the list.", hits=[])
        index = 0
    if index >= len(hits):
        return dict(answer=f"I found only {len(hits)} project entries in the list.", hits=[])
    label, body = hits[index]
    topic = None
    if re.search(r"\b(how long|duration|how many months)\b", q):
        topic = "duration"
    elif re.search(r"\b(technolog(?:y|ies)|tech stack|tools|frameworks|languages)\b", q):
        topic = "tools"
    elif re.fullmatch(r"(?:(?:what about|how about|and|describe|explain) )?(?:the )?(?:first|second|third|fourth|fifth|last) (?:one|project)", q):
        topic = "details" if q.startswith(("describe", "explain")) else previous.get("project_topic", "details")
    if not topic:
        return None
    answer = (project_summary(body) or body) + " [1]"
    if topic == "duration":
        span = SPAN.search(body)
        title = listing["answer"].splitlines()[index].rsplit(" [", 1)[0]
        if span and span[2][-1].isdigit() and month_index(span[2]) >= month_index(span[1]):
            count = month_index(span[2]) - month_index(span[1]) + 1
            answer = f"{title} spanned {duration(count)} ({span[1]} to {span[2]}, counting both months) [1]."
        else:
            answer = f"I couldn't verify a completed date range for {title} [1]."
    return dict(answer=answer, hits=[(label, body)], project_focus=index, project_topic=topic)
