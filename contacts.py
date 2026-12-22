"""Extract explicit contact fields without sending private details to a model."""
import re

REQUEST = re.compile(
    r"(?:(?:please|what|is|are|tell|me|show|give|find|get|the|my|his|her|their|candidate|s) )*"
    r"(?P<field>(?:phone|mobile|cell|cellphone|telephone|tel|contact)(?: (?:no|nos|number|numbers))?"
    r"|e ?mail(?: (?:id|address))?|contact (?:info|information|details))"
    r"(?: (?:in|from|on) (?:the |my |this )?(?:resume|cv|document|pdf))?"
)
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
PHONE = re.compile(r"(?<![\w+])(?:\+\s*)?(?:\(\d{2,4}\)[ .-]*)?\d(?:[ ().\-\u2010-\u2014]{0,3}\d){6,14}(?!\w)")
LABEL = re.compile(r"\b(?:phone|mobile|cell|telephone|tel|contact|call|whatsapp)(?:\s*(?:number|no\.?))?[\s:.=-]*$",re.I)


def contacts(question, groups, evidence=False):
    text = " ".join(re.findall(r"\w+",question.casefold()))
    match = REQUEST.fullmatch(text)
    if not match or not groups:
        return None
    field = match["field"]
    both = field in {"contact", "contact details", "contact information", "contact info"}
    email = field.startswith("e")
    hits, lines, seen = [], [], set()
    for rows,_ in groups:
        for index,(label,body,_) in enumerate(rows):
            found = []
            if both or email:
                found.extend(EMAIL.findall(body))
            if both or not email:
                for candidate in PHONE.finditer(body):
                    value = candidate.group()
                    digits = re.sub(r"\D","",value)
                    before = body[max(0,candidate.start()-40):candidate.start()]
                    if not 7 <= len(digits) <= 15:
                        continue
                    if re.search(r"\b(?:id|account|invoice|order|employee|reference|ref|isbn)(?: number| no)?[\s:#.-]*$",before,re.I):
                        continue
                    labelled = LABEL.search(before)
                    header = index == 0 and candidate.start()<300 and EMAIL.search(body[:450])
                    if labelled or (len(digits)>=10 and (value.startswith("+") or header)):
                        found.append(value)
            for value in found:
                identity = (label.partition(" / ")[0],value.casefold())
                if identity in seen:
                    continue
                seen.add(identity)
                if (label,body) not in hits:
                    hits.append((label,body))
                lines.append(f"{value} [{hits.index((label,body))+1}]")
                if len(lines)>=10:
                    break
            if len(lines)>=10:
                break
        if len(lines)>=10:
            break
    if not hits:
        return dict(answer="I couldn't verify that contact detail in the selected files.",hits=[])
    return dict(answer="Matching contact passages" if evidence else "\n".join(lines),hits=hits)
