"""Sentence rules for Version 2 extraction. Owner: Sachi.

One rule set per field. `find(field_id, sentence)` yields (value, start, end): the value as written in the
sentence, and the character span of the evidence (so extract.py can cut a quote of at most 200 characters that
holds the value). Nothing here guesses:

- a rule fires only on an explicit phrase ("founded in", "capacity of", "efficiency of");
- a number is kept only together with its unit or currency, and a range stays a range ("90 to 95%");
- a value is always a piece of the sentence itself, never rewritten, so the quote still proves it.

The fields follow the six template blocks: company, money, product, IP, technology, cost. The two personal
fields (ceo, contact) have no rules on purpose.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Callable, Iterable, Optional

YEAR = r"(1[89]\d{2}|20\d{2})"
CAP = r"[A-Z][\w.'’&-]*"
SEP = r"\s*(?:-|–|—|to)\s*"          # range separator: "90-95", "90 to 95"
NUM = r"(?:\d{1,3}(?:[,.]\d{3})+(?![\d])|\d+(?:[.,]\d+)?)"
NUMR = rf"{NUM}(?:{SEP}{NUM})?"       # a number or a range of numbers
CURRENCY = r"(?:€|\$|£|¥|US\$|USD|EUR|GBP|CHF|SEK|NOK|DKK|JPY|CAD|AUD|INR)"
SCALE = r"(?:thousand|million|billion|mn|bn|[kKmMbB])(?![A-Za-z])"
MONEY_ONE = (rf"{CURRENCY}\s?\d[\d,.]*(?:\s?{SCALE})?"
             rf"|\d[\d,.]*\s?(?:{SCALE}\s?)?(?:euros?|dollars?|pounds?|EUR|USD|GBP|CHF|SEK)\b")
MONEY = rf"(?:{MONEY_ONE})(?:{SEP}(?:{MONEY_ONE}|\d[\d,.]*\s?{SCALE}))?"
PER = r"(?:\s*(?:/|per)\s*(?:kWh|MWh|kW|MW|kg|tonne|ton|unit|year|yr|month|h|hour|m3|Nm3))?"
STOPWORDS = {"a", "an", "the", "and", "or", "of", "to", "for", "in", "on", "with", "by", "that", "which", "is",
             "are", "as", "at", "from", "into", "its", "their", "our", "this", "these"}


def _trim(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip(" ,.;:–—-")


def _clause(value: str, low: int = 6, high: int = 140) -> Optional[str]:
    """A clause taken from a sentence: cut at "which" / "that" / a dash, trailing small words removed."""
    value = re.split(r"\s+(?:which|that|whose)\b|\s+[–—]\s+|,\s*(?:and|but)\s", value, maxsplit=1)[0]
    words = _trim(value).split()
    while words and words[-1].lower().strip(",") in STOPWORDS:
        words.pop()
    value = " ".join(words).rstrip(",")
    if len(value) > high:
        value = value[:high].rsplit(" ", 1)[0].rstrip(", ")
    return value if len(value) >= low else None


# ---------- location ----------

COUNTRIES = {
    "uk", "u.k.", "united kingdom", "england", "scotland", "wales", "northern ireland", "ireland", "usa", "us", "u.s.",
    "u.s.a.", "united states", "canada", "mexico", "brazil", "argentina", "chile", "colombia", "germany", "france",
    "italy", "spain", "portugal", "netherlands", "the netherlands", "holland", "belgium", "luxembourg", "switzerland",
    "austria", "denmark", "sweden", "norway", "finland", "iceland", "estonia", "latvia", "lithuania", "poland",
    "czechia", "czech republic", "slovakia", "hungary", "romania", "bulgaria", "greece", "croatia", "slovenia",
    "serbia", "turkey", "türkiye", "ukraine", "israel", "uae", "united arab emirates", "saudi arabia", "qatar",
    "egypt", "morocco", "south africa", "nigeria", "kenya", "india", "pakistan", "china", "japan", "south korea",
    "korea", "taiwan", "singapore", "malaysia", "thailand", "vietnam", "indonesia", "philippines", "australia",
    "new zealand",
}
REGION_ONLY = {"europe", "asia", "africa", "north america", "south america", "latin america", "scandinavia",
               "the nordics", "emea", "apac", "the world", "the us", "the uk"}
REGION_WORDS = {"county", "province", "state", "region", "district", "oblast", "canton", "prefecture"}
LOCATION_STOP = {"The", "This", "Our", "We", "In", "Its", "A", "An", "Both", "Each", "All", "Their", "These"}
_CONN = r"(?:am|an der|upon|on|de|del|la|le|of|des|di|da|van|von|en)"
_PART = rf"{CAP}(?:\s+(?:{_CONN}\s+)?{CAP}){{0,3}}"
PLACE_RX = re.compile(rf"(?:England and Wales|{_PART}(?:,\s*(?:the\s+)?{_PART}){{0,2}})")
LOCATION_TRIGGER = re.compile(
    r"\b(?:headquartered|based|located|registered|incorporated|head office(?:\s+is)?|headquarters(?:\s+(?:is|are))?|"
    r"HQ(?:\s+is)?)\s+(?:in|at)\s+", re.I)


def clean_location(raw: str) -> Optional[str]:
    """A place phrase as written ("Espoo, Finland"), or None when it is cut off, too vague or not one place.
    Prefers "City, Country"; rejects a bare county or region ("Warwickshire"), a continent, and a list of several
    countries (those are markets or offices, not a head office)."""
    parts = [p.strip(" .") for p in raw.strip(" ,.").split(",") if p.strip(" .")]
    while parts and parts[0].split()[0] in LOCATION_STOP and parts[0] != "The Hague":
        words = parts[0].split()[1:]
        parts[0] = " ".join(words)
        if not parts[0]:
            parts.pop(0)
    parts = [p for p in parts if p and p not in LOCATION_STOP]
    if not parts:
        return None
    lowered = [p.lower() for p in parts]
    if len(parts) > 1 and all(p in COUNTRIES for p in lowered):
        return None
    if len(parts) == 1:
        one = lowered[0]
        words = one.split()
        if (one in REGION_ONLY or one.endswith("shire") or words[-1] in REGION_WORDS
                or (len(words) > 1 and words[0] in REGION_WORDS)):
            return None
    return ", ".join(parts)


def _locations(sentence: str) -> Iterable[tuple[str, int, int]]:
    for trig in LOCATION_TRIGGER.finditer(sentence):
        m = PLACE_RX.match(sentence, trig.end())
        if not m:
            continue
        place = clean_location(m.group(0))
        if place and place in sentence[m.start():m.end() + 1]:
            yield place, m.start(), m.start() + len(place)
        elif place:
            # the cleaned phrase dropped a leading stop word; keep the evidence span of the match
            idx = sentence.find(place, m.start())
            if idx >= 0:
                yield place, idx, idx + len(place)


# ---------- generic helpers ----------

def _regex_rules(rules: list[tuple[re.Pattern, int]], sentence: str,
                 clean: Optional[Callable[[str], Optional[str]]] = None) -> Iterable[tuple[str, int, int]]:
    for rx, group in rules:
        for m in rx.finditer(sentence):
            value = _trim(m.group(group))
            if clean is not None:
                value = clean(value)
            if value:
                yield value, m.start(), m.end()


def _name_list(sentence: str, pos: int, max_items: int = 6) -> Optional[tuple[str, int]]:
    """A list of capitalised names starting at `pos` ("Alpha Ventures, Beta Capital and Gamma Fund").
    Returns (text, end) or None."""
    token = rf"{CAP}(?:\s+(?:&|of|for|de|van|von|{CAP}))*"
    rx = re.compile(rf"{token}(?:\s*,\s*(?:and\s+)?{token}|\s+and\s+{token}){{0,{max_items - 1}}}")
    m = rx.match(sentence, pos)
    if not m:
        return None
    text = _trim(m.group(0))
    first = text.split()[0] if text else ""
    if first in LOCATION_STOP or first.lower() in STOPWORDS:
        return None
    return text, m.start() + len(m.group(0))


def _lists_after(trigger: re.Pattern, sentence: str, clean: Optional[Callable[[str], Optional[str]]] = None):
    for m in trigger.finditer(sentence):
        got = _name_list(sentence, m.end())
        if got:
            value = _trim(got[0])
            value = clean(value) if clean else value
            if value:
                yield value, m.start(), got[1]


# ---------- company block ----------

FOUNDED = (
    re.compile(r"\b(?:founded|established|incorporated|formed|set up|spun out)\b[^.?!]{0,40}?\b" + YEAR + r"\b", re.I),
    re.compile(r"\b(?:in business|operating|operational|active|trading)\s+since\s+" + YEAR + r"\b", re.I),
    re.compile(r"\b" + YEAR + r"\s*[-–:,]?\s*(?:founded|established|company founded)\b", re.I),
)
COMPANY_TYPES = (
    (re.compile(r"\bspin[- ]?(?:off|out)\b", re.I), "spin-off"),
    (re.compile(r"\b(?:publicly (?:traded|listed)|listed on the [A-Z][\w ]{1,30}(?:stock )?exchange|"
                r"(?:NASDAQ|NYSE|LSE|Euronext)[: ]+[A-Z]{1,5})\b", re.I), "stock market listed"),
    (re.compile(r"\bprivately[- ]held\b|\bprivate company\b", re.I), "private"),
    (re.compile(r"\b(?:a |wholly[- ]owned )?subsidiary of\b", re.I), "subsidiary"),
    (re.compile(r"\bjoint venture\b", re.I), "joint venture"),
    (re.compile(r"\bstart-?up\b", re.I), "start-up"),
)
EMPLOYEES = (
    re.compile(rf"\b({NUM}(?:{SEP}{NUM})?)\s*\+?\s*(?:full[- ]time\s+)?(?:employees|staff members|staff|team members|"
               r"engineers and staff)\b", re.I),
    re.compile(rf"\bteam of\s+(?:over\s+|more than\s+|about\s+|around\s+)?({NUM})\b", re.I),
    re.compile(rf"\bemploys\s+(?:over\s+|more than\s+|about\s+|around\s+)?({NUM}(?:{SEP}{NUM})?)\b", re.I),
    re.compile(rf"\b({NUM})\s+people\s+(?:work|are employed|are working)\b", re.I),
)
# employees must be a plain count; a number that is a year or a percentage is not
_EMP_BAD = re.compile(r"^(?:19|20)\d{2}$")


def _employees(sentence: str):
    """A count or a range, as written ("1,200", "11-50", "50 to 100"). A year is not a head count."""
    for value, s, e in _regex_rules([(rx, 1) for rx in EMPLOYEES], sentence):
        nums = [re.sub(r"[,.](?=\d{3}\b)", "", p.strip()) for p in re.split(SEP, value)]
        if any(_EMP_BAD.match(n) for n in nums) or not all(n.isdigit() and 0 < int(n) < 1_000_000 for n in nums):
            continue
        yield value, s, e


def _founded(sentence: str):
    for rx in FOUNDED:
        for m in rx.finditer(sentence):
            year = m.group(1)
            if int(year) <= datetime.now().year:
                yield year, m.start(), m.end()


def _company_type(sentence: str):
    """The type as written in the sentence ("spin-off", "privately held", "listed on the Tokyo Stock Exchange"),
    so the quote always holds the value."""
    for rx, _ in COMPANY_TYPES:
        for m in rx.finditer(sentence):
            yield _trim(m.group(0)), m.start(), m.end()


# ---------- money block ----------

_FUND_VERB = r"(?:raised|secured|closed|received|attracted|obtained|completed|landed|won|awarded|granted)"
_QUAL = r"(?:a\s+)?(?:total\s+of\s+|about\s+|around\s+|over\s+|more\s+than\s+|nearly\s+|up\s+to\s+|approximately\s+)?"
INVESTMENT = (
    (re.compile(rf"\b{_FUND_VERB}\s+{_QUAL}({MONEY})", re.I), 1),
    (re.compile(rf"\b({MONEY})\s+(?:in\s+)?(?:pre-?seed|seed|series\s+[A-F]\d?|bridge|growth|funding|investment|"
                r"financing|grant|round|equity)\b", re.I), 1),
    (re.compile(rf"\b(?:total\s+)?(?:funding|investments?|financing|capital)\s+(?:of|totalling|totaling|worth)\s+"
                rf"{_QUAL}({MONEY})", re.I), 1),
)
REVENUE = (
    (re.compile(rf"\b(?:annual|yearly|total|net)?\s*(?:revenues?|turnover|sales)\s+(?:of|was|were|reached|totalled|"
                rf"totaled|exceeded|grew to|came to|at|:)\s+{_QUAL}({MONEY})", re.I), 1),
    (re.compile(rf"\b(?:generated|reported|recorded|achieved)\s+{_QUAL}({MONEY})\s+(?:in\s+)?"
                r"(?:revenues?|turnover|sales)\b", re.I), 1),
)
PHASE = (
    (re.compile(r"\b(pre-?seed|seed|series\s+[A-F]\d?\+?|bridge|growth)\s+(?:round|funding|financing|investment|"
                r"stage|capital|extension)\b", re.I), 1),
    (re.compile(r"\b" + _FUND_VERB + r"\b[^.;]{0,50}?\b(pre-?seed|seed|series\s+[A-F]\d?\+?)\b", re.I), 1),
)
INVESTOR_TRIGGER = re.compile(
    r"\b(?:led by|co-?led by|backed by|funded by|financed by|investors?\s+(?:include|including|are|such as)|"
    r"investment from|participation from|participated|with participation of|supported by investors such as)\s+"
    r"(?:the\s+)?", re.I)
LOOKING_FOR = re.compile(
    r"\b(?:looking\s+(?:for|to\s+(?:raise|find|partner|secure|attract))|seeking|searching\s+for|in\s+search\s+of|"
    r"open\s+to|we\s+are\s+raising|currently\s+raising|plans?\s+to\s+raise)\s+([^.;:!?]{5,160})", re.I)
LOOKING_KEYWORDS = re.compile(r"\b(?:partners?|partnerships?|investors?|investment|funding|capital|customers?|"
                              r"pilots?|collaborations?|licen[cs]ing|licensees?|offtake|distributors?|talent|"
                              r"strategic|joint development|round|financing)\b", re.I)


def _money(sentence: str, rules):
    def clean(v):
        v = _trim(v)
        return v if re.search(r"\d", v) else None
    yield from _regex_rules(rules, sentence, clean)


def _looking_for(sentence: str):
    for m in LOOKING_FOR.finditer(sentence):
        value = _clause(m.group(0), 10, 150)
        if value and LOOKING_KEYWORDS.search(value):
            idx = sentence.find(value, m.start())
            if idx >= 0:
                yield value, idx, idx + len(value)


# ---------- product block ----------

MAIN_PRODUCT = (
    (re.compile(r"\b(?:our|the company['’]s|its)\s+(?:main|flagship|core|first|key|primary)\s+(?:product|solution|"
                r"technology|system|platform|offering)(?:\s+is|\s+are|,)\s+(?:called\s+|named\s+)?([^.;:!?]{8,200})",
                re.I), 1),
    (re.compile(r"\b(?:flagship|main|core)\s+product\s*[:,]?\s+(?:the\s+)?([A-Z][^.;:!?]{3,160})"), 1),
    (re.compile(r"\b(?:develops?|developing|builds?|manufactures?|produces?|designs?|makes?|"
                r"commercialises?|commercializes?)\s+(?:and\s+(?:builds?|sells?|manufactures?|installs?|"
                r"operates?)\s+)?((?:[a-z-]+\s+){0,4}(?:compressors?|pumps?|heat pumps?|chillers?|systems?|"
                r"electrolys\w+|storage|solutions?|technolog\w+|equipment|machines?|modules?|units?|plants?|"
                r"platforms?|devices?|reactors?|heaters?|exchangers?)\b[^.;:!?]{0,100})", re.I), 1),
)
OTHER_PRODUCTS = (
    (re.compile(r"\b(?:also\s+(?:offers?|develops?|provides?|sells?|makes?|produces?)|other\s+products?\s+(?:include|are)|"
                r"additional\s+products?\s+(?:include|are)|product\s+(?:range|portfolio|line)\s+(?:includes?|"
                r"consists of|covers)|portfolio\s+(?:includes?|consists of|covers)|products?\s+include)\s+"
                r"([^.;:!?]{8,200})", re.I), 1),
)
MARKET_WORDS = (r"(?:markets?|industr(?:y|ies)|sectors?|utilit(?:y|ies)|manufacturers?|operators?|customers|users|"
                r"grid|data cent\w+|automotive|aerospace|chemicals?|steel|cement|pharma\w*|food|semiconductors?|"
                r"mining|maritime|shipping|oil and gas|hydrogen|energy|retail|logistics|buildings?|municipal\w*)")
TARGET_MARKET = (
    (re.compile(r"\b(?:target(?:s|ing)?|serves?|serving|designed for|aimed at|addresses|addressing|"
                r"focus(?:es|ed)? on|sold to|intended for|markets? (?:include|are|is))\s+(?:the\s+)?"
                r"([^.;:!?]{8,160})", re.I), 1),
)
CUSTOMER_TRIGGER = re.compile(
    r"\b(?:(?:our\s+)?(?:customers|clients|users)\s+(?:include|including|such as|are)|trusted by|customers? like|"
    r"(?:delivered|supplied|sold|installed|shipped)\s+(?:units?\s+|systems?\s+|products?\s+)?to|"
    r"(?:signed|agreement|contract|order)\s+with|pilot(?:s)?\s+with|working with|partnered with|partners? include)\s+"
    r"(?:the\s+)?", re.I)
OPERATING_UNITS = (
    r"(?:units?|systems?|installations?|plants?|machines?|compressors?|projects?|sites?|pilots?|stations?|"
    r"demonstrators?|prototypes?|heat pumps?|modules?|chillers?|electrolys\w+)")
COUNT_WORD = (r"(?:\d[\d,]*|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
              r"fifteen|sixteen|seventeen|eighteen|nineteen|twenty)")
STATUS = (r"(?:in operation|operating|operational|installed|deployed|running|in service|delivered|in the field)\b")
IN_OPERATION = (
    re.compile(rf"\b({COUNT_WORD})\s+((?:[\w-]+\s+){{0,2}}{OPERATING_UNITS})\s+(?:are |is |have been |has been |were |"
               rf"was )?(?:currently\s+)?{STATUS}", re.I),
    re.compile(rf"\b(?:installed|deployed|delivered|operating|operates|operate|running)\s+({COUNT_WORD})\s+"
               rf"((?:[\w-]+\s+){{0,2}}{OPERATING_UNITS})\b", re.I),
)
CAPACITY = (
    (re.compile(rf"\b(?:production|manufacturing|factory|annual|yearly)\s+capacity\s+(?:of|is|reaches|up to|:|at)\s+"
                rf"(?:up to\s+|about\s+|around\s+|over\s+)?({NUMR}\s*(?:{OPERATING_UNITS}|MW|GW|kW|MWh|GWh|kg|tonnes?|"
                rf"tons?|t|m3|litres?|liters?)\b{PER})", re.I), 1),
    (re.compile(rf"\b(?:produce|manufacture|build|deliver|assemble|ship)s?\s+(?:up to\s+|about\s+|around\s+)?"
                rf"({NUMR}\s+{OPERATING_UNITS}\s+(?:per|a|each|every)\s+(?:year|month|week))\b", re.I), 1),
)


def _word_number(value: str) -> str:
    words = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
             "nine": "9", "ten": "10", "twelve": "12"}
    return words.get(value.lower(), value)


def _in_operation(sentence: str):
    for rx in IN_OPERATION:
        for m in rx.finditer(sentence):
            yield _trim(f"{m.group(1)} {m.group(2)}"), m.start(), m.end()


def _market(value: str) -> Optional[str]:
    value = _clause(value, 8, 150)
    return value if value and re.search(MARKET_WORDS, value, re.I) else None


# ---------- IP block ----------

PATENTS = (
    (re.compile(r"\b(\d{1,4})\s+(?:granted\s+|issued\s+|registered\s+|international\s+)?(?:patents?|"
                r"patent families)\b(?!\s+(?:pending|applications?))", re.I), 1),
    (re.compile(r"\bpatent portfolio of\s+(?:over\s+|more than\s+)?(\d{1,4})\b", re.I), 1),
    (re.compile(r"\bholds?\s+(?:over\s+|more than\s+)?(\d{1,4})\s+(?:\w+\s+)?patents?\b", re.I), 1),
)
IP_PEOPLE = (
    (re.compile(r"\b((?:in-house\s+|experienced\s+|dedicated\s+)?(?:patent attorneys?|patent engineers?|"
                r"IP (?:counsel|team|department|specialists?|experts?|managers?)|patent (?:team|department)))\b",
                re.I), 1),
)


# ---------- technology block ----------

EFFICIENCY = (
    (re.compile(rf"\b(?:[a-z-]+\s+){{0,2}}efficienc(?:y|ies)\s+(?:of|up to|above|over|exceeding|reaching|reaches|is|are|"
                rf"at|around|about|between|as high as|of up to|:)?\s*((?:{NUM})(?:\s*%)?(?:{SEP}(?:{NUM}))?\s*%)",
                re.I), 1),
    (re.compile(rf"((?:{NUM})(?:\s*%)?(?:{SEP}(?:{NUM}))?\s*%)\s+(?:[a-z-]+\s+){{0,2}}efficien", re.I), 1),
    (re.compile(rf"\b(?:COP|coefficient of performance)\s+(?:of|up to|above|over|is|at|:)?\s*(?:up to\s+)?"
                rf"({NUM}(?:{SEP}{NUM})?)\b", re.I), 1),
    (re.compile(rf"\b(?:energy|power|specific energy)\s+consumption\s+(?:of|is|as low as|at|:)?\s*"
                rf"({NUMR}\s*kWh\s*/\s*(?:kg|Nm3|m3|t))", re.I), 1),
)
MATERIAL_WORDS = (r"(?:steel|stainless|aluminium|aluminum|titanium|ceramics?|membranes?|polymers?|graphene|carbon|"
                  r"copper|zeolite|metal hydrides?|alloys?|composites?|silicon|lithium|nickel|platinum|iron|salt|"
                  r"glass|plastic|catalysts?|electrolytes?|magnesium|vanadium|graphite|fib(?:er|re)s?|rubber|"
                  r"cobalt|manganese|hydrogen storage alloy|sand|concrete|silica)")
MATERIALS = re.compile(r"\b(?:made\s+(?:of|from|with)|constructed\s+(?:of|from)|built\s+(?:of|from)|"
                       r"consists?\s+of|composed\s+of|containing|using|uses?|based\s+on|manufactured\s+(?:from|of))\s+"
                       r"([^.;:!?]{5,140})", re.I)
PRESSURE = re.compile(rf"(?<![\w.])(?:up to |above |over |below |under )?({NUMR}\s*(?:bar[ga]?|MPa|kPa|psi|atm)\b)", re.I)
TEMPERATURE = re.compile(rf"(?<![\w.])(?:up to |above |over |below |under |from )?(-?\d+(?:[.,]\d+)?(?:{SEP}-?\d+"
                         rf"(?:[.,]\d+)?)?\s*(?:°\s?[CF]\b|º\s?[CF]\b|degrees?\s+(?:Celsius|Fahrenheit|C|F)\b|K\b))")
FLOW = re.compile(rf"(?<![\w.])({NUMR}\s*(?:Nm3|m3|m³|l|L|kg|t)\s*/\s*(?:h|hr|min|s|day))\b")
OPERATING_CONTEXT = re.compile(r"\b(?:operat\w+|pressure|temperatur\w+|rated|working|compress\w*|deliver\w*|discharge|"
                               r"outlet|inlet|flow|capacity|conditions?|range|up to)\b", re.I)
LIFETIME = (
    (re.compile(rf"\b(?:lifetime|service life|design life|life ?span|useful life|operating life|working life)\s+"
                rf"(?:of|is|are|up to|exceeding|exceeds|over|above|:)?\s*(?:up to\s+|over\s+|more than\s+|about\s+|"
                rf"around\s+)?({NUMR}\s*(?:years?|yrs?|hours?|hrs?|cycles?|charge cycles|operating hours|months?))",
                re.I), 1),
    (re.compile(rf"\b(?:designed|built|rated|expected|guaranteed)\s+(?:to\s+last|for|to\s+operate\s+for)\s+"
                rf"(?:up to\s+|over\s+|more than\s+|about\s+|around\s+)?({NUMR}\s*(?:years?|yrs?|hours?|hrs?|"
                rf"cycles?|operating hours))", re.I), 1),
    (re.compile(rf"\b({NUMR}\s*(?:-\s*)?(?:years?|yrs?)(?:['’]?\s*|\s+)(?:lifetime|service life|design life|"
                rf"life ?span|warranty))", re.I), 1),
)
MAINTENANCE = (
    (re.compile(r"\b(maintenance[- ]free|low[- ]maintenance|no moving parts|no maintenance(?: required)?|"
                r"minimal maintenance|requires? (?:little|minimal|no) maintenance|zero maintenance)\b", re.I), 1),
    (re.compile(rf"\b((?:service|maintenance|inspection|overhaul)\s+(?:interval|intervals|cycle|every)\s+(?:of\s+)?"
                rf"(?:up to\s+|about\s+|around\s+)?{NUMR}\s*(?:hours?|hrs?|years?|months?|weeks?|cycles?|km|operating "
                rf"hours))", re.I), 1),
    (re.compile(rf"\b((?:serviced|inspected|maintained|overhauled)\s+every\s+{NUMR}\s*(?:hours?|years?|months?|"
                rf"weeks?|operating hours))", re.I), 1),
)
OPERATING_PRINCIPLE = (
    (re.compile(r"\b(?:works|operates|functions)\s+(?:by|on the principle of|based on|through|using)\s+"
                r"([^.;:!?]{12,200})", re.I), 1),
    (re.compile(r"\bbased on (?:the\s+)?(?:principle|technology|process|concept|effect|reaction)\s+of\s+"
                r"([^.;:!?]{8,160})", re.I), 1),
    (re.compile(r"\b(?:uses?|using|utili[sz]es?)\s+([^.;:!?]{6,100}?)\s+to\s+((?:compress|store|separate|convert|"
                r"generate|cool|heat|purify|produce|capture|pump|move|extract|recover|transfer|charge|dry|"
                r"liquef\w+|electrolys\w+)\b[^.;:!?]{3,100})", re.I), 0),
)


def _efficiency(sentence: str):
    for rx, group in EFFICIENCY:
        for m in rx.finditer(sentence):
            value = _trim(m.group(group))
            if not value:
                continue
            if not re.search(r"%|percent|kWh", value, re.I) and "COP" not in m.group(0).upper() \
                    and "coefficient" not in m.group(0).lower():
                continue
            # a COP value keeps its label so the number has a meaning
            if rx is EFFICIENCY[2][0]:
                value = _trim(m.group(0))
            yield value, m.start(), m.end()


def _materials(sentence: str):
    for m in MATERIALS.finditer(sentence):
        value = _clause(re.split(r"\s+(?:to|for|in order to)\s+", m.group(1), maxsplit=1)[0], 5, 130)
        value = re.sub(r"^(?:a|an|the)\s+", "", value or "", flags=re.I) or None
        if value and re.search(MATERIAL_WORDS, value, re.I):
            idx = sentence.find(value, m.start(1))
            if idx >= 0:
                yield value, idx, idx + len(value)


def _operating_conditions(sentence: str):
    if not OPERATING_CONTEXT.search(sentence):
        return
    for rx in (PRESSURE, TEMPERATURE, FLOW):
        for m in rx.finditer(sentence):
            value = re.sub(r"\s+", " ", m.group(1)).strip(" ,.;:")
            if value:
                yield value, m.start(1), m.end(1)


def _operating_principle(sentence: str):
    for rx, group in OPERATING_PRINCIPLE:
        for m in rx.finditer(sentence):
            if group == 0:  # "uses X to <verb> ..." : keep the whole phrase as written
                value = _clause(m.group(0), 20, 160)
            else:
                value = _clause(m.group(group), 12, 160)
            if value:
                idx = sentence.find(value, m.start())
                if idx >= 0:
                    yield value, idx, idx + len(value)


# ---------- cost block ----------

PRODUCT_COST = (
    (re.compile(rf"(?<!operating )(?<!running )(?<!maintenance )(?<!energy )(?<!service )(?<!licen[cs]e )\b"
                rf"(?:price|capex|capital cost|unit cost|purchase cost|cost)\s+(?:of|is|are|at|around|about|"
                rf"approximately|from|starting at|below|under|less than|up to|:)\s*(?:up to\s+|about\s+|around\s+|"
                rf"approximately\s+|from\s+)?({MONEY}{PER})", re.I), 1),
    (re.compile(rf"\b(?:priced|costs?|sells?|retails?)\s+(?:at|from|around|about|approximately|for|between)\s+"
                rf"({MONEY}{PER})", re.I), 1),
)
RUNNING_COST = (
    (re.compile(rf"\b(?:operating|operational|running|maintenance|service|energy|licen[cs]e)\s+"
                rf"(?:costs?|expenses?|fees?|charges?)\s+(?:of|is|are|at|around|about|approximately|from|below|under|"
                rf"less than|up to|:)?\s*(?:up to\s+|about\s+|around\s+|approximately\s+)?({MONEY}{PER})", re.I), 1),
    (re.compile(rf"\bOPEX\s+(?:of|is|at|around|about|:)?\s*({MONEY}{PER})", re.I), 1),
)


# ---------- the rule table ----------

def _location_rules(s): return _locations(s)
def _patents(s): return _regex_rules(list(PATENTS), s, lambda v: v if v.isdigit() and 0 < int(v) < 10_000 else None)
def _investment(s): return _money(s, INVESTMENT)
def _revenue(s): return _money(s, REVENUE)
def _phase(s): return _regex_rules(list(PHASE), s)
def _investors(s): return _lists_after(INVESTOR_TRIGGER, s)
def _main_product(s): return _regex_rules(list(MAIN_PRODUCT), s, lambda v: _clause(v, 8, 140))
def _other_products(s): return _regex_rules(list(OTHER_PRODUCTS), s, lambda v: _clause(v, 8, 160))
def _target_market(s): return _regex_rules(list(TARGET_MARKET), s, _market)
def _customers(s): return _lists_after(CUSTOMER_TRIGGER, s)
PLANNED = re.compile(r"\b(?:planned|plans?|will|aims?|expected|targets?|targeted|future|upcoming|under construction|"
                     r"intends?|proposed)\b", re.I)


def _capacity(s):
    """Capacity that exists today. A planned or expected capacity is a plan, not a fact, so it is skipped."""
    return () if PLANNED.search(s) else _regex_rules(list(CAPACITY), s)
def _lifetime(s): return _regex_rules(list(LIFETIME), s)
def _maintenance(s): return _regex_rules(list(MAINTENANCE), s, lambda v: _trim(v))
def _product_cost(s): return _money(s, PRODUCT_COST)
def _running_cost(s): return _money(s, RUNNING_COST)


def _ip_people(sentence: str):
    """Roles that show an IP background (a patent attorney, an IP team). No names: people are personal data."""
    return _regex_rules(list(IP_PEOPLE), sentence)


RULES: dict[str, Callable[[str], Iterable[tuple[str, int, int]]]] = {
    "location": _location_rules, "founded": _founded, "company_type": _company_type, "employees": _employees,
    "revenue": _revenue, "investment": _investment, "investment_phase": _phase, "investors": _investors,
    "looking_for": _looking_for, "products_in_operation": _in_operation, "patent_count": _patents,
    "ip_people": _ip_people,
    "main_product": _main_product, "other_products": _other_products, "target_market": _target_market,
    "customers": _customers, "production_capacity": _capacity, "product_cost": _product_cost,
    "running_cost": _running_cost,
    "operating_principle": _operating_principle, "efficiency": _efficiency, "materials": _materials,
    "operating_conditions": _operating_conditions, "lifetime": _lifetime, "maintenance": _maintenance,
}
RULE_FIELDS = tuple(RULES)
# Facts that pages often state about a whole sector. On the company's own site a sentence for these fields
# only counts when it is about the company: it names the company or says we/our/it, or it has no sector-wide
# wording ("The hydrogen sector in Europe employs 5000 people" is not the company's head count).
COMPANY_SCOPE = frozenset({"location", "founded", "company_type", "employees", "revenue", "investment",
                           "investment_phase", "patent_count"})
FIRST_PERSON = re.compile(r"\b(?:we|our|us|the company|the startup|the team|its|it)\b", re.I)
SECTOR_WORDS = re.compile(r"\b(?:global|globally|worldwide|world|market|markets|industry|industries|sector|sectors|"
                          r"europe|european|economy|nations?|national|countries|region|average|typical|analysts|"
                          r"forecasts?|estimated|estimates)\b", re.I)


def about_company(sentence: str, company: str) -> bool:
    first = company.split()[0].lower() if company else ""
    if (first and first in sentence.lower()) or FIRST_PERSON.search(sentence):
        return True
    return not SECTOR_WORDS.search(sentence)


def find(field_id: str, sentence: str) -> Iterable[tuple[str, int, int]]:
    """(value, start, end) matches of one field in one sentence, each value once."""
    rule = RULES.get(field_id)
    seen: set[str] = set()
    for value, start, end in (rule(sentence) if rule else ()):
        if value.lower() not in seen:
            seen.add(value.lower())
            yield value, start, end
