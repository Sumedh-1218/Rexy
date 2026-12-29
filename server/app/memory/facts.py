"""Conservative, explicit fact extraction. Unconfirmed values never enter durable history."""
import re
from dataclasses import dataclass

SECRET = re.compile(r"\b(?:password|passwd|passcode|secret|otp|api[ _-]?key|private key|cvv|pin|access token|api token|oauth token|refresh token|bearer|recovery phrase)\b|(?:sk-|ghp_|AIza|AKIA)[\w-]{10,}|(?:postgres(?:ql)?|redis)://\S+", re.I)
PRIVATE = re.compile(r"\b(?:salary|income|earnings|wealth|debt|balance|bank account|account number|credit card|debit card|address|phone|email address|mobile number|passport|pan number|medical history|health condition|disease|cancer|hiv|mental illness|net worth|credit score|financial account|earn|paycheck|home location|ssn|aadhaar|birthday|date of birth|dob|diagnosis|diagnosed|blood (?:type|group|pressure)|allerg\w*|medication|meds|diabet\w*|asthma|depression|medical|religion|sexual\w*|pregnan\w*|disability|mental health)\b|[\w.+-]+@[\w.-]+|(?:\d[\s-]?){9}|\[(email|number|ID|payment ID)\]", re.I)
ASK = re.compile(r"^(?:rexy[, ]+)?(?:what|when|how|which|why|where|who|do |did |is |can |could |tell me|recall|remind me (?:of|about))", re.I)
CAP = re.compile(r"\b(?:dining|eating out|restaurant|food)\s+(?:spending\s+)?(?:cap|budget|limit|allowance)\s*(?:(?:is|of|at|to|was|=|:)\s*)?((?:₹|INR|Rs\.?)?\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:rupees|INR))?(?:\s*(?:(?:per|each|a|/)\s*(?:week|month|day|year)|monthly|weekly|daily))?)", re.I)


@dataclass
class Fact:
    key: str
    value: str
    sensitive: bool = False


def sensitive(text):
    return bool(PRIVATE.search(text))


def extract(text):
    t = re.sub(r"^(?:(?:hey )?rexy[,\s]+)?(?:please )?(?:remember (?:that )?)?", "", text.strip(), flags=re.I).rstrip("!. ")
    if not t or t.endswith("?") or ASK.search(t) or SECRET.search(t):
        return None
    if re.search(r"\[(?:number|email|payment ID|ID)\]",t,re.I):
        return None
    if sensitive(t):
        if re.match(r"^(my |i (?:am|have|take|earn|live|was)|i'm |private |sensitive )", t, re.I):
            pair = re.split(r"\s+(?:is|are)\s+|:\s*", re.sub("^my ", "", t, flags=re.I), maxsplit=1, flags=re.I)
            if len(pair)==2 and re.fullmatch(r"[\w ]{1,32}", pair[0]):
                return Fact(pair[0].lower().replace(" ", "_"),pair[1][:300],True)
            return Fact("private_note", t[:300], True)
        return None
    match = CAP.search(t)
    if match and re.match(r"^(?:my|set|dining|food|restaurant|eating|change|update|keep)\b", t, re.I):
        return Fact("dining_cap", match[1].strip())
    for key,pattern in [
        ("name", r"(?:my name is|call me|i go by)\s+([\w'’-]+(?: [\w'’-]+){0,3})"),
        ("goal", r"(?:my (?:main |next )?goal is|i (?:aim|want) to)\s+(.{2,220})"),
        ("preference", r"i (?:prefer|like|love)\s+(.{2,180})"),
        ("recurring_topic", r"i (?:often|usually|regularly) (?:ask about|study|work on)\s+(.{2,150})"),
    ]:
        m = re.fullmatch(pattern,t,re.I)
        if m:
            return Fact(key,m[1])
    m = re.fullmatch(r"my favou?rite ([\w ]{1,24}) is (.{1,100})",t,re.I)
    if m:
        return Fact("favorite_"+m[1].lower().replace(" ","_"), m[2])
    # Unknown personal statements need a review, even without a known sensitive term.
    if re.match(r"^my [\w ]{1,32} (?:is|are) .+",t,re.I):
        key,value = re.split(" (?:is|are) ", t[3:], maxsplit=1,flags=re.I)
        return Fact(key.lower().replace(" ","_"),value[:300],True)
    return None


def subject(text):
    lower=re.sub(r" (?:again|please|now|currently|today)[?!.]*$","",text.lower())
    if re.search(r"\b(dining|eating out|food budget|restaurants?|meal limit)\b", lower):
        return "dining_cap"
    if re.search(r"\b(my name|who am i|call me)\b", lower):
        return "name"
    if re.search(r"\b(goals?|aim|ambition|working toward)\b",lower):
        return "goal"
    if re.search(r"\b(prefer\w*|do i like)\b", lower):
        return "preference"
    if re.search(r"recurring|often ask|usually ask",lower):
        return "recurring_topic"
    m=re.search(r"\bmy ([\w ]{1,34})",lower)
    return m[1].strip().replace("favourite","favorite").replace(" ","_") if m else None

