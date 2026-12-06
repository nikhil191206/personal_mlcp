"""Builds data/brain/synthetic.json: 300 good and 300 bad made-up sentences for the fact brain (sachi4.md task S3).

    python data/brain/make_synthetic.py            # writes data/brain/synthetic.json; same output every run (seed 7)

Every company and product name below is invented, so nothing false about a real brand is taught. Places are real.
No personal names. A candidate is dropped when RapidFuzz token_set_ratio with any kept sentence is 92 or more.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

from rapidfuzz import fuzz, process

SEED = 7
OUT = Path(__file__).with_name("synthetic.json")

# ---------- invented names ----------
COMPANIES = [
    "Norvane Air Systems", "Keltrix Compression", "Brakmore Industries", "Saldane Pneumatics", "Vortell Group",
    "Hexmoor Air", "Quellbridge Compressors", "Ostrava Fluidtech", "Torrin Machine Works", "Pellam Energy Equipment",
    "Draymark Gas Solutions", "Calvesta Industrial", "Ferrowind Compressors", "Lunetek Vacuum", "Marrow Peak Engineering",
    "Grenhalt Airpower", "Tavrin Process Gas", "Ombrex Filtration", "Silvaro Drives", "Kestamo Blowers",
    "Ardent Ridge Pneumatic", "Belcastra Compressor Co.", "Rivolta Dryers", "Zentaro Air Tools", "Halvic Gas Systems",
    "Corvane Rotary", "Nimbrel Industrial", "Ustaro Compression", "Pendrake Air Treatment", "Velmora Pumps",
]
SHORT = {c: c.split()[0] for c in COMPANIES}
OFFTOPIC_FIRMS = [
    "Mapleford Bakery", "Lumen Bay Cosmetics", "Pinecrest Toys", "Harborline Cruises", "Silkwood Fashion House",
    "Brightleaf Coffee", "Orchard Lane Wines", "Copperfield Pet Foods", "Glimmer Games Studio", "Sundale Yoga Retreats",
    "Featherstone Books", "Bluewater Surf Shop", "Rosethorn Florists", "Driftwood Furniture", "Starling Music Academy",
]
PRODUCT_WORDS = ["rotary screw compressor", "oil-free compressor", "refrigerated dryer", "desiccant dryer", "vacuum pump",
                 "centrifugal compressor", "nitrogen generator", "portable diesel compressor", "low-pressure blower",
                 "electric portable compressor", "piston compressor", "heat-of-compression dryer", "booster compressor",
                 "process gas compressor", "condensate drain", "inline filter", "air receiver", "screw blower"]
PLACES = ["Ohio", "Texas", "Pune", "Monterrey", "Gdansk", "Brno", "Chennai", "Ontario", "Bavaria", "Queensland",
          "São Paulo", "Wuxi", "Rotterdam", "Lyon", "Nagoya", "Johannesburg", "Izmir", "Valencia", "Tennessee", "Alberta",
          "Kraków", "Hanoi", "Durban", "Perth", "Gothenburg", "Leipzig", "Seville", "Ahmedabad", "Manila", "Calgary"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December"]
ROLES = ["chief financial officer", "president of its service division", "head of operations", "chief technology officer",
         "managing director for Europe", "vice president of sales", "general manager for Asia", "head of engineering",
         "chief operating officer", "director of aftermarket service"]
INDUSTRIES = ["food and beverage", "pharmaceutical", "mining", "textile", "automotive", "semiconductor", "brewing",
              "oil and gas", "wastewater", "plastics", "steel", "paper", "glass", "electronics", "cement"]
STANDARDS = ["ISO 8573-1 Class 0", "ISO 50001", "API 618", "API 672", "ATEX Zone 2", "EU Ecodesign", "IE5 motor efficiency",
             "UL 508A", "CSA B51", "ISO 1217 Annex E"]


def code(r):
    return r.choice("ABCDEFGHKLMNPRSTVXZ") + r.choice("ABCDEFGHKLMNPRSTVXZ") + "-" + str(r.choice(range(110, 990, 10)))


def fill(r, t):
    c = r.choice(COMPANIES)
    c2 = r.choice([x for x in COMPANIES if x != c])
    vals = {
        "C": c, "c": SHORT[c], "C2": c2, "c2": SHORT[c2], "P": code(r), "P2": code(r), "kind": r.choice(PRODUCT_WORDS),
        "place": r.choice(PLACES), "place2": r.choice(PLACES), "month": r.choice(MONTHS), "year": r.choice(["2025", "2026", "2027"]),
        "day": str(r.randint(2, 28)), "role": r.choice(ROLES), "ind": r.choice(INDUSTRIES), "std": r.choice(STANDARDS),
        "hp": str(r.choice([15, 20, 30, 40, 50, 75, 100, 125, 150, 200, 250, 300, 350])),
        "hp2": str(r.choice([400, 450, 500, 600, 700, 800])), "pct": str(r.randint(4, 38)),
        "m": str(r.choice([3, 5, 8, 12, 15, 18, 22, 25, 30, 40, 45, 60, 75, 90, 110, 140])),
        "n": str(r.choice([2, 3, 4, 5, 6, 7, 8, 9, 12, 14, 16, 20, 24, 30])), "sqft": f"{r.randint(20, 240)},000",
        "jobs": str(r.choice([40, 60, 85, 120, 150, 200, 250, 320, 400])), "cfm": str(r.choice([90, 185, 250, 375, 600, 900, 1200, 1600])),
        "psi": str(r.choice([100, 125, 150, 175, 200, 350])), "q": r.choice(["first", "second", "third", "fourth"]),
        "off": r.choice(OFFTOPIC_FIRMS), "db": str(r.choice([58, 62, 65, 67, 69, 71, 74])),
        "dec": str(r.randint(2, 9)), "cfm2": str(r.choice([1800, 2200, 2600, 3000, 3500])),
        "kw": str(r.choice([7.5, 11, 15, 22, 37, 45, 55, 75, 90, 110, 160])),
    }
    out = re.sub(r"\{(\w+)\}", lambda m: vals[m.group(1)], t)
    out = re.sub(r"\b([Aa]) (?=[aeiouAEIOU])", lambda m: m.group(1) + "n ", out)       # "a oil-free" -> "an oil-free"
    return re.sub(r"(\w)s's\b", r"\1s'", out)                                         # "Blowers's" -> "Blowers'"


# ---------- good: who did what, with a concrete detail ----------
GOOD = {
    "acquisition": [
        "{C} acquired {C2}, a maker of {kind}s based in {place}, for ${m} million.",
        "{C} completed its purchase of {C2} on {month} {day}, {year}, adding {jobs} employees in {place}.",
        "{C} agreed to buy the {kind} business of {C2} in a deal valued at ${m} million.",
        "{c} has taken a {pct}% stake in {C2}, a {place} supplier of {kind}s to the {ind} sector.",
        "On {month} {day}, {C} closed the acquisition of {C2}, its distributor in {place} since {year}.",
        "{C} bought {C2}'s service network in {place}, which covers {n} branches and about {jobs} technicians.",
        "The acquisition of {C2} gives {C} a second {kind} factory, located in {place}.",
        "{C} said its takeover of {C2} was cleared by regulators in {place} in {month} {year}.",
    ],
    "product_launch": [
        "{C} launched the {P}, a {hp} hp {kind} rated at {cfm} cfm and {psi} psig.",
        "{C} introduced the {P} {kind}, which uses {pct}% less energy than the model it replaces.",
        "The new {P} from {C} is a {kind} available in {hp} and {hp2} hp versions.",
        "{c} released its {P} series of {kind}s for {ind} plants on {month} {day}, {year}.",
        "{C} unveiled the {P}, a {kind} that runs at {db} dB(A) and fits through a standard door.",
        "{C} has started shipping the {P} {kind}, first shown at a trade fair in {place} in {month}.",
        "With the {P}, {C} adds a {kw} kW {kind} with a built-in variable speed drive to its range.",
        "{C} brought out a {kind} line called {P} with delivery from {cfm} to {cfm2} cfm.",
    ],
    "expansion": [
        "{C} opened a {sqft}-square-foot {kind} plant in {place} that will employ {jobs} people.",
        "{C} will invest ${m} million to double {kind} output at its {place} factory by {year}.",
        "{c} broke ground on a new service center in {place} on {month} {day}, {year}.",
        "{C} is moving its {kind} assembly from {place} to a larger site in {place2}.",
        "{C} added {n} new production lines for {kind}s at its plant in {place}.",
        "{C} opened a sales office in {place}, its {n}th branch outside its home market.",
        "A ${m} million test center for {kind}s opened at {C}'s {place} campus in {month}.",
        "{C} plans to hire {jobs} workers in {place} after winning new orders for {kind}s.",
    ],
    "regulation": [
        "{C}'s {P} {kind} received {std} certification in {month} {year}.",
        "From {month} {year}, {kind}s sold in {place} must meet {std} rules.",
        "{C} said all of its {kind}s now comply with {std} after a {n}-month redesign.",
        "Regulators in {place} approved {C}'s {P} {kind} for use in hazardous areas in {month}.",
        "{C} became the first maker of {kind}s in {place} to be audited to {std}.",
        "The {P} {kind} from {C} passed {std} testing at a lab in {place}.",
        "A rule taking effect in {place} on {month} {day}, {year} sets minimum efficiency levels for {kind}s.",
        "{C} recalled {jobs} {kind}s in {place} after a valve fault was found in {month}.",
    ],
    "partnership": [
        "{C} and {C2} signed a {n}-year deal to supply {kind}s to {ind} plants in {place}.",
        "{C} named {C2} its exclusive distributor for {kind}s in {place} starting {month} {year}.",
        "{C} will build {kind}s under license from {C2} at its factory in {place}.",
        "{C} partnered with {C2} to fit IoT monitoring to {n},000 installed {kind}s.",
        "{C} and {C2} formed a joint venture in {place} to make {kind}s for the {ind} sector.",
        "{C2} chose {C} to service its fleet of {n} {kind}s across {place} for {n} years.",
        "Under a deal signed on {month} {day}, {C} will supply {C2} with {kind}s for {place} projects.",
        "{C} and {C2} agreed to develop a hydrogen {kind} together, with prototypes due in {year}.",
    ],
    "appointment": [
        "{C} appointed a new {role}, effective {month} {day}, {year}.",
        "{C} named its head of {place} operations as {role} from {month} {year}.",
        "{C}'s board approved the appointment of a {role} after a {n}-month search.",
        "{C} hired a {role} from {C2} to lead its {kind} business.",
        "{C} said its {role} will retire in {month} {year} after {n} years with the company.",
        "{C} promoted its {place} plant manager to {role} on {month} {day}.",
        "{C} created a new {role} post to oversee its {n} factories.",
        "{C} has a new {role} based in {place}, the company said on {month} {day}.",
    ],
    "financial_results": [
        "{C} reported {q}-quarter sales of ${m} million, up {pct}% from a year earlier.",
        "{C}'s {kind} orders rose {pct}% in the {q} quarter of {year}.",
        "{C} posted an operating margin of {pct}% for {year}, helped by service revenue.",
        "{C} cut its {year} revenue forecast by {pct}% after weaker {kind} demand in {place}.",
        "{C} said its order backlog reached ${m} million at the end of {month}.",
        "Service revenue at {C} grew {pct}% to ${m} million in the {q} quarter.",
        "{C} will pay a dividend of {n} cents a share after record {year} earnings.",
        "{C}'s net profit fell {pct}% in {year} as steel costs rose.",
    ],
    "product_spec": [
        "The {P} {kind} from {C} delivers {cfm} cfm at {psi} psig with a {kw} kW motor.",
        "{C}'s {P} runs at {db} dB(A) and weighs {jobs} kilograms.",
        "The {P} {kind} by {C} has a pressure dew point of -40°F and a {n}-year warranty.",
        "{C} rates its {P} {kind} at {kw} kW and {pct}% lower specific power than the previous model.",
        "Each {P} {kind} from {C} ships with a {n}-inch touchscreen controller and {std} certification.",
        "{C}'s {P} {kind} uses R-513A refrigerant and handles inlet air up to {m}°C.",
        "The {P} from {C} comes in {n} sizes from {hp} to {hp2} hp, air- or water-cooled.",
        "{C} says the {P} {kind} needs service only every {n},000 hours.",
    ],
    "event": [
        "{C} showed {n} new {kind}s at a trade fair in {place} on {month} {day}, {year}.",
        "{C} held its annual dealer meeting in {place} in {month}, with {jobs} partners attending.",
        "{C} won an industry award for its {P} {kind} at a ceremony in {place} in {month} {year}.",
        "{C} hosted {n} customers from the {ind} sector at its {place} plant on {month} {day}.",
        "A fire on {month} {day} stopped {kind} production at {C}'s {place} plant for {n} days.",
        "{C} marked {dec}0 years in {place} with an open day at its factory in {month} {year}.",
        "{C} trained {jobs} technicians on its {kind}s at a new academy in {place} in {year}.",
        "{C}'s {place} plant reached one million operating hours without a lost-time injury in {month}.",
    ],
}

# ---------- bad: the eight codes; templates marked with * look like facts (numbers or event verbs) ----------
BAD = {
    "question": [
        "Is a {kind} the right choice for a {hp} hp {ind} plant?", "*How much can a {P} {kind} save in a year?",
        "What does {std} certification mean for your {kind}?", "Why do {kind}s fail early in hot climates?",
        "*Did {C} really cut energy use by {pct}% with the {P}?", "Which {kind} is best for a small {ind} shop?",
        "*Will the {hp} hp {P} from {C} handle {cfm} cfm?", "How often should a {kind} be serviced?",
        "What is the difference between a fixed-speed {kind} and one with VSD?", "*Can a {kind} run at {psi} psig all day?",
        "Are oil-free {kind}s worth the extra cost?", "Should {ind} plants switch to electric portables?",
    ],
    "how_to_advice": [
        "*Learn how the {P} from {C} cuts energy costs by {pct}%.", "Find out why {ind} plants are choosing {kind}s.",
        "*You can save up to {pct}% by fixing leaks before buying a new {kind}.",
        "Check your {kind} filters every month to keep pressure stable.",
        "In this article we explain how to size a {kind} for your plant.",
        "*Install a receiver of {n} gallons per cfm to protect your {kind}.",
        "Make sure your {kind} sits in a clean, well-ventilated room.", "Watch the video to see how {C} services a {kind}.",
        "*Contact {C} today to book a free audit of your {hp} hp system.",
        "Discover how a {kind} can help your {ind} business grow.", "Explore the {P} range and pick the model that fits your needs.",
        "*Download the {year} guide to learn how {kind}s reduce costs by {pct}%.",
    ],
    "advertising": [
        "{C} is a world-class provider of best-in-class {kind}s.",
        "*With over {dec}0 years of excellence, {C} delivers unmatched quality to every customer.",
        "{C} offers a comprehensive portfolio of solutions for every compressed air need.",
        "Experience the legendary reliability that only {C} can deliver.",
        "*{C}, the industry leader since {year}, makes {kind}s that are second to none.",
        "{C}'s state-of-the-art {kind}s set the standard for performance.",
        "Trusted by customers worldwide, {C} is your one-stop shop for {kind}s.",
        "*Over {jobs} satisfied customers can't be wrong: choose {C}.",
        "{C} is the leading provider of innovative {kind} solutions.", "Quality, value and service: that is the {C} promise.",
        "*{C} has been the trusted partner of {ind} plants for {dec}0 years.",
    ],
    "vague_reference": [
        "*These units launched in {month} with {pct}% lower energy use.", "*It opened a second plant in {place} last year.",
        "They said the new {kind}s would ship in {month}.", "*This brings the total to {n} factories worldwide.",
        "*The company added {jobs} jobs at the site in {year}.", "It also includes remote monitoring and alarms.",
        "*These models are available in {hp} and {hp2} hp versions.", "He will lead the {kind} business from {place}.",
        "*They reported sales of ${m} million for the quarter.", "This allows plants to cut energy use and downtime.",
        "*She joined the firm in {year} and now runs {n} divisions.", "*The deal is expected to close in {month}.",
    ],
    "cut_off": [
        "*{C} announced that its new {kind} plant in {place} will", "{C} said the {P} would be available from",
        "*“We expect the {P} to change how {ind} plants buy air, said the manager at the {place} launch.",
        "*{C} launched the <b>{P}</b> {kind} in {place}.", "*Sales of {kind}s at {C} rose {pct}% (compared with",
        "{C}'s new {kind} line, which was first shown in {place} and", "*{C} hired {jobs} workers in {place} &amp; {place2}.",
        "*<PERSON> was named {role} at {C} in {month}.", "*{C} opened a plant in {place} on {month}",
        "Key benefits of the {P} {kind} series", "*{C} reported revenue of ${m} million, an increase of",
        "The {kind} market in {place} is growing because of the",
    ],
    "page_text": [
        "Subscribe to the {c} newsletter for monthly product news.", "*© {year} {C}. All rights reserved.",
        "Read more about the {P} {kind} on our product page.", "This site uses cookies to improve your experience.",
        "*Call {n}00-555-01{n} for a quote on {kind}s.", "Click here to download the {P} brochure.",
        "Privacy policy | Terms of use | Contact {c}", "*For more information, visit www.{c}-air.example.",
        "Follow {C} on social media for the latest updates.", "Sign up to receive {c} service reminders.",
        "Back to top | Products | {kind}s | Service", "*Copyright {year} {C}, {place}.",
    ],
    "off_topic": [
        "*{off} opened a second store in {place} on {month} {day}, {year}.",
        "*{off} reported {q}-quarter sales of ${m} million.", "*{off} launched a spring collection in {place}.",
        "*{off} named a new chief executive in {month}.", "*{off} will hire {jobs} staff for its {place} outlets.",
        "*{off} won a design award in {place} in {year}.", "The city of {place} will host a food festival in {month}.",
        "*{off} bought a rival chain for ${m} million.", "Local schools in {place} start the new term in {month}.",
        "*{off} moved its headquarters to {place} this {month}.", "*{off} expects {pct}% growth in online orders in {year}.",
        # energy and public-policy news: real sites mix these in, and they are not about our market
        "*The Department of Energy announced ${m} million in funding for grid upgrades in {place}.",
        "*The U.S. Department of Energy selected {n} projects in {place} to expand domestic energy production.",
        "*The state of {place} approved a ${m} million plan to modernize its electric grid by {year}.",
        "*Federal regulators approved a new natural gas pipeline running through {place} in {month}.",
        "*The Secretary of Energy visited {place} on {month} {day} to discuss national energy policy.",
        "*A utility in {place} will add {m} megawatts of solar capacity by {year}.",
        "*The administration unveiled a {year} plan to lower household electricity prices by {pct}%.",
        "*Lawmakers in {place} voted on a bill to expand offshore wind leasing in {month}.",
        "*The agency opened applications for ${m} million in clean hydrogen research grants.",
        "*Oil and gas producers in {place} reported {pct}% higher output in the {q} quarter.",
        "*The national laboratory in {place} announced a battery research partnership with {n} universities.",
        "Energy security remains a priority for the administration and Congress.",
        "*Electricity demand from data centers is expected to rise {pct}% by {year}, officials said.",
        "*The Energy Department launched a program to speed up permits for transmission lines in {place}.",
    ],
    "no_detail": [
        "Efficiency matters to every operation.", "Reliable compressed air is important for modern factories.",
        "Maintenance is key to long equipment life.", "Energy costs are a concern for many plants.",
        "The industry continues to evolve.", "Customers want solutions that work.", "Quality air makes a difference.",
        "Good planning leads to better results.", "Downtime is expensive for any business.",
        "Innovation drives the market forward.", "Every plant has different air needs.", "Sustainability is a growing priority.",
    ],
}
EVENT_VERB = re.compile(r"\b(?:launch|open|acquir|bought|named|hired|reported|announc|signed|won|moved|added|joined|"
                        r"introduc|expand|rose|cut)\w*", re.IGNORECASE)
NO_DETAIL_OPENERS = ["", "In general, ", "Today, ", "Above all, ", "For most sites, ", "In practice, ", "Simply put, ",
                     "Over time, ", "Across the sector, ", "In the end, ", "For many owners, ", "As always, "]
TAILS = ["", "", ", the company said", ", it said in a statement", ", a spokesperson confirmed", ", the firm said"]


def _variant(r, t: str, style: str) -> str:
    """One filled sentence; a short optional tail keeps near copies apart."""
    s = fill(r, t)
    if style != "no_detail" and s.endswith(".") and " said" not in s and r.random() < 0.5:
        tail = fill(r, r.choice(TAILS))
        if tail:
            s = s[:-1] + tail + "."
    return s


def build() -> dict:
    r = random.Random(SEED)
    kept: list[str] = []
    items: list[dict] = []

    def try_add(text, label, reason, style, hard):
        if not 40 <= len(text) <= 200 or "@" in text:
            return False
        if kept and process.extractOne(text, kept, scorer=fuzz.token_set_ratio, score_cutoff=92):
            return False
        kept.append(text)
        items.append({"text": text, "label": label, "bad_reason": reason, "origin": "synthetic", "style": style,
                      "hard_negative": hard})
        return True

    styles = list(GOOD)
    per_style = [34] * 3 + [33] * 6                      # 300 good across 9 styles
    for style, want in zip(styles, per_style):
        got = tries = 0
        while got < want:
            tries += 1
            if tries > 20000:
                raise RuntimeError(f"could not make {want} distinct {style} sentences")
            got += try_add(_variant(r, r.choice(GOOD[style]), style), "good", None, style, False)

    codes = list(BAD)
    per_code = [38] * 4 + [37] * 4                       # 300 bad across 8 codes
    for reason, want in zip(codes, per_code):
        got = tries = 0
        while got < want:
            tries += 1
            if tries > 20000:
                raise RuntimeError(f"could not make {want} distinct {reason} sentences")
            t = r.choice(BAD[reason])
            looks_like_fact = t.startswith("*")
            t = t.lstrip("*")
            if reason == "no_detail":
                base = t[0].lower() + t[1:] if (op := r.choice(NO_DETAIL_OPENERS)) else t
                s = fill(r, op + base)
                topic = r.choice(INDUSTRIES)
                if r.random() < 0.6:
                    s = s[:-1] + f" in {topic}." if not s.endswith(f"{topic}.") else s
            else:
                s = fill(r, t)
            hard = reason != "no_detail" and (looks_like_fact or bool(re.search(r"\d", s)) or bool(EVENT_VERB.search(s)))
            got += try_add(s, "bad", reason, "general" if reason != "off_topic" else "off_topic", hard)

    r.shuffle(items)
    g = b = 0
    for it in items:
        if it["label"] == "good":
            g += 1
            it["id"] = f"syn_g_{g:03d}"
        else:
            b += 1
            it["id"] = f"syn_b_{b:03d}"
    items.sort(key=lambda x: x["id"])
    return {"version": 1, "seed": SEED, "generator": "data/brain/make_synthetic.py",
            "items": [{k: it[k] for k in ("id", "text", "label", "bad_reason", "origin", "style", "hard_negative")}
                      for it in items]}


if __name__ == "__main__":
    data = build()
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    hard = sum(i["hard_negative"] for i in data["items"])
    print(f"wrote {OUT} with {len(data['items'])} items, {hard} hard negatives")
