"""Month-level employment coverage for explicitly dated resume sections."""
import calendar
from datetime import date
import re

MONTHS = {name[:3].lower(): n for n, name in enumerate(calendar.month_name) if name}
MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
STAMP = rf"{MONTH}\.?\s+(?:19|20)\d{{2}}"
SPAN = re.compile(rf"\b({STAMP})\s*(?:[-\u2010-\u2015]|to|through)\s*({STAMP}|present|current|now|ongoing)\b", re.I)
SECTION = re.compile(r"^(?:(?:professional|work|employment|industry|relevant|internship|career) )?(?:experience|history|internships?)$", re.I)


def month_index(stamp):
    return int(stamp[-4:])*12 + MONTHS[stamp[:3].lower()] - 1


def duration(count):
    years, months = divmod(count,12)
    return " ".join(f"{n} {unit}" + ("s" if n!=1 else "")
                    for n,unit in [(years,"year"),(months,"month")] if n) or "0 months"


def experience_answer(question, rows, today=None):
    q = " ".join(re.findall(r"\w+",question.lower()))
    if not re.fullmatch(r"(?:(?:what is|how many|calculate|tell me|give me|my|the|total|years?|months?|of|professional|work|working|overall|relevant|full time|his|her|their|candidate|s) )*(?:experience|exp|yoe)(?: (?:in years|in months|do i have|does he have|does she have|including internships?|excluding internships?|without internships?))?",q):
        return None
    today = today or date.today()
    now = today.year*12 + today.month-1
    all_months, regular, seen = set(), set(), set()
    hits, lines = [], []
    for label, body, _ in rows:
        section = label.split(" / ")[-1].strip()
        if not SECTION.fullmatch(section):
            continue
        previous = 0
        for match in SPAN.finditer(body):
            prefix = body[previous:match.start()]
            previous = match.end()
            start, end = match.groups()
            first = month_index(start)
            last = min(now,month_index(end)) if end[-1].isdigit() else now
            if first>last or (label,match.group()) in seen:
                continue
            seen.add((label,match.group()))
            intern = bool(re.search(r"\bintern(?:ship)?s?\b",section+" "+prefix[-150:],re.I))
            all_months.update(range(first,last+1))
            if not intern:
                regular.update(range(first,last+1))
            if (label,body) not in hits:
                hits.append((label,body))
            suffix = " (internship)" if intern else ""
            lines.append(f"{start} to {end}{suffix} [{hits.index((label,body))+1}]")
    if not hits:
        return None
    months_only = bool(re.search(r"\bmonths?\b", q))
    def format_total(count):
        if months_only:
            return f"{count} month" + ("s" if count != 1 else "")
        return duration(count)
    totals = [f"About {format_total(len(all_months))} across the dated roles"]
    if len(regular)!=len(all_months):
        totals = [f"{format_total(len(all_months))} including internships",
                  f"{format_total(len(regular))} excluding internships"]
        if "without" in q or "excluding" in q or "full time" in q:
            totals.reverse()
        totals[0] = "About " + totals[0]
    answer = " and ".join(totals)+f" as of {today:%d %B %Y}.\n\n"+"\n".join(lines)
    answer += "\n\nCalendar-month estimate. Each listed month counts once, including partial months. Exact days are unknown."
    return dict(answer=answer, hits=hits, experience_unit="months" if months_only else "years",
                months_by_basis={"including": len(all_months), "excluding": len(regular)})


def followup_experience(question, previous, rows):
    unit = previous.get("experience_unit")
    if unit not in ("months", "years"):
        return None
    text = " ".join(re.findall(r"\w+", question.lower()))
    match = re.fullmatch(r"(?:(?:and|what about|how about|now|only|just) )*(including|excluding|with|without) (?:the )?(?:internships?|them|it)(?: in (months|years))?", text)
    if not match:
        return None
    direction = "excluding" if match[1] in ("excluding", "without") else "including"
    return experience_answer(f"{match[2] or unit} of experience {direction} internships", rows)
