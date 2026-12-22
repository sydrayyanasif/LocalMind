"""Resolve short resume questions against the correct sections."""
from pathlib import Path
import re
from experience import SPAN

COUNTRIES = Path(__file__).with_name("countries.txt").read_text(encoding="utf-8-sig").splitlines()
COUNTRIES.extend(["USA","U.S.A.","UK","UAE","South Korea","Vietnam","Turkey"])
COUNTRY = re.compile(r"(?<!\w)(?:"+"|".join(map(re.escape, sorted(COUNTRIES,key=len,reverse=True)))+r")(?!\w)",re.I)
LOCATION = re.compile(r"\b(?:where (?:does |do |is )?(?:he|she|they|i|the candidate|the applicant) (?:live|lives|reside|stay|based|located)|(?:his |her |their |my )?(?:home address|residence|location|country)(?: of residence)?)$")
PROJECT = re.compile(r"(?:(?:list|show|tell|me|about|all|my|the|his|her|their|please|what|are|is|which|these|candidate|s|describe|give) )*(?:live )?projects?(?: (?:list|details|in this resume|has he done|has she done))?")
SECTION = re.compile(r"\bprojects?\b",re.I)


def field_answer(question, groups, search=False):
    q = " ".join(re.findall(r"\w+",question.casefold()))
    if not groups:
        return None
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
                sections = [r for r in rows if SECTION.search(r[1])]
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
    return dict(answer="Matching passages" if search else "\n".join(lines),hits=hits)
