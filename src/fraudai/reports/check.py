"""Checks wording from an LLM against the locked evidence, before anyone sees it (decision 43).

It is strict on purpose. A correct sentence may be blocked, and then the report has no summary.
A sentence may only use words from the evidence it cites, plus the joining words in GLUE. So it
cannot bring in a new idea, but it can still put the evidence's own words together wrongly.
"""

import re
from html import unescape
from typing import NamedTuple

MOST_SENTENCES = 5
MOST_CHARACTERS = 160  # in one sentence, so the handler report stays on one page

# These words change a fact, so the cited evidence must use them too.
ONLY_IF_IN_EVIDENCE = {
    "number": """zero one two three four five six seven eight nine ten eleven twelve thirteen
        fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty
        seventy eighty ninety hundred hundreds thousand thousands million first second third
        quarter half double twice triple dozen couple single percent cent no none all every each
        both most majority many several few always""",
    "direction": """raise raises raised raising lower lowers lowered lowering increase increased
        increases decrease decreased decreases reduce reduced reduces push pushed up down above
        below beyond under over exceeds more fewer less higher highest lowest""",
    "negation": "not never cannot neither nor without",
}
BANNED = re.compile(
    r"\b(fraud\w*|guilt\w*|crim\w+|suspicio\w*|suspect\w*|li(?:e|es|ed|ar|ars)|lying|dishonest\w*"
    r"|decei\w+|decept\w+|staged|fak\w+|bogus|scam\w*|illegal\w*|deliberate\w*|cheat\w*"
    r"|reject\w*|den(?:y|ies|ied|ial)|declin\w+|refus\w+|withh\w+|delay\w*"
    r"|gender|sex|(?:fe)?males?|m[ae]n|wom[ae]n|he|him|his|she|hers?|young\w*|elderly"
    r"|ages?|aged|old|older)\b",
    re.IGNORECASE,
)
# Joining words, and the words our own prompt asks for. They carry no fact by themselves.
GLUE = """a an the this that these those it its is are was were be been has have had of on in at
    to for from by with as and but while because so which against than when where there here
    also among about compared typical checked claim claims score signal result evidence
    possible innocent explanation simulated data"""

# How bad each broken rule is. The first group a sentence falls into is its verdict.
SUPPORTED, PARTLY = "supported", "partially supported"
CONTRADICTED, UNSUPPORTED, UNVERIFIABLE = "contradicted", "unsupported", "unverifiable"
VERDICTS = {
    CONTRADICTED: {"number", "name", "result", "direction", "negation"},
    UNSUPPORTED: {"banned", "new word", "fact name", "who is confirmed", "stated as fact"},
    UNVERIFIABLE: {"no ID", "one ID", "unknown ID", "format", "one sentence", "characters"},
    PARTLY: {"confirmed", "omission", "length"},
}
# A reader could act wrongly on any of these, so a summary with one can never be validated.
CRITICAL = VERDICTS[CONTRADICTED] | {"banned", "new word", "who is confirmed"}

RESULTS = {
    "flagged": re.compile(r"\bflag", re.IGNORECASE),
    "nothing found": re.compile(r"\bnothing\b.*\bfound\b", re.IGNORECASE),
    "could not check": re.compile(r"\bcould not (be )?check", re.IGNORECASE),
}
CLAIM_ID = re.compile(r"\b\d+_\d+\b")
PARTY = re.compile(
    r"\b(garage|broker|person|claim)s?\s+(?:number\s+|no\.?\s+)?(N?\d+)\b(?![.,]\d|%)",
    re.IGNORECASE,
)


class Problem(NamedTuple):
    line: int  # 0 means the summary as a whole
    rule: str
    detail: str


class Evidence(NamedTuple):
    name: str  # what a claim, ranking or reason item is called
    text: str  # everything a sentence citing this ID may draw on
    result: str  # a signal's result, or the whole text for anything else
    fixed: list[str]  # wording we wrote ourselves, which may break the wording rules


def shown(value) -> str:
    """Numbers as a person would write them. A missing value is said to be missing."""
    if value is None:
        return "None recorded"
    if isinstance(value, float):
        return f"{value:,.2f}"
    return f"{value:,}" if isinstance(value, int) else str(value)


def sentences(text: str) -> list[str]:
    return re.split(r"(?<=\.)\s+", text)


def evidence(pack: dict) -> dict[str, Evidence]:
    found = {}

    def add(item: dict, parts: list, name: str = "", result: str = "", fixed: str = "") -> None:
        text = " . ".join(str(part) for part in parts)
        found[item["id"]] = Evidence(name, text, result or text, sentences(fixed))

    for fact in pack["claim"] + pack["ranking"]:
        add(fact, [fact["name"], shown(fact["value"])], fact["name"])
    for r in pack["reasons"]:
        parts = [r["name"], r["value"], r["typical_checked_claim"], r["effect"]]
        add(r, parts, r["name"])
    for s in pack["signals"]:
        behind = []
        for case in s["evidence"].get("confirmed", []):
            behind += [case["claim"], *(party["id"] for party in case["through"])]
        for other in s["evidence"].get("through_people", []):
            behind += [other["claim"], *other["people"]]
        for earlier in s["evidence"].get("earlier", []):
            behind += [earlier["claim"], f"{earlier['years_before']:.2f}"]
        innocent = s["innocent_explanation"]
        parts = [s["name"], s["status"], s["reason"], innocent, *behind]
        add(s, parts, s["name"], s["status"], innocent)
    for item in pack["gaps"] + pack["notes"]:
        add(item, [item["text"]], fixed=item["text"])
    return found


def _named(text: str) -> tuple[set[str], list[str]]:
    """The claims and parties in a text, then every other number, in order."""
    names = set(CLAIM_ID.findall(text))
    text = CLAIM_ID.sub(" ", text)
    names |= {f"{kind} {number}".lower() for kind, number in PARTY.findall(text)}
    numbers = [word.strip(".,;:()'\"") for word in PARTY.sub(" ", text).split()]
    return names, [word for word in numbers if re.search(r"\d", word)]


def _words(text: str) -> set[str]:
    # "this one" means the claim, not the number 1.
    return set(re.findall(r"[a-z]+(?:'t)?", text.lower().replace("this one", "")))


def _in_order(wanted: list[str], available: list[str]) -> bool:
    """11 of 17 must not become 17 of 11, so the numbers must keep the evidence's order."""
    rest = iter(available)
    return all(number in rest for number in wanted)


def _short(name: str) -> str:
    """A fact's name without any extra note after a comma or in brackets."""
    return re.split(r" \(|, ", name)[0].lower()


def _facts(sentence: str, cited: str, source: Evidence):
    """The rule and the detail for every way a sentence differs from its evidence."""
    names, numbers = _named(sentence)
    known_names, known_numbers = _named(source.text)
    # Without this, "The car is worth 679.90" could cite the claim amount.
    if cited[0] in "CKR" and _short(source.name) not in sentence.lower():
        yield "fact name", f'must say "{_short(source.name)}"'
    for name in sorted(names - known_names):
        yield "name", f"{name} is not in {cited}"
    numbers = [n for n in numbers if n != cited]
    if wrong := [n for n in numbers if n not in known_numbers]:
        yield "number", f"{', '.join(wrong)} is not in {cited}"
    elif not _in_order(numbers, known_numbers):
        yield "number", f"{', '.join(numbers)} is not the order in {cited}"
    # "4.2% of claims" is a different fact from "4.2%", so "of" must be in the evidence too.
    elif shares := [n for n in re.findall(r"[\d.,]+%? of\b", sentence) if n not in source.text]:
        yield "number", f"{', '.join(shares)} is not in {cited}"
    if re.search(r"(?<!\d)%", sentence):
        yield "number", "a % sign must touch its number"

    words, known_words = _words(sentence), _words(source.text)
    for rule, guarded in ONLY_IF_IN_EVIDENCE.items():
        for word in sorted(words & set(guarded.split()) - known_words):
            yield rule, f'"{word}" is not in {cited}'
    for word in sorted(w for w in words - known_words if w.endswith("n't")):
        yield "negation", f'"{word}" is not in {cited}'

    stated = [name for name, pattern in RESULTS.items() if pattern.search(sentence)]
    for name in stated:
        if not RESULTS[name].search(source.result):
            yield "result", f'{cited} is not "{name}"'
    if re.search(r"\bnot\b.*\bflag", sentence, re.IGNORECASE):
        yield "result", 'say "nothing found" or "could not check"'
    # A signal's name, such as "Unusual connections", sounds like a finding.
    sounds_flagged = re.search(r"\b(unusual\w*|repeat\w*|high)\b", sentence, re.IGNORECASE)
    quiet = cited.startswith("S") and source.result != "flagged"
    if quiet and sounds_flagged and not stated and sentence not in source.fixed:
        yield "result", f"{cited} is not flagged"


def _wording(sentence: str, source: Evidence):
    if sentence in source.fixed:
        return
    # Our own labels are allowed, such as "Links to confirmed cases".
    rest = sentence
    if source.name:
        rest = re.sub(re.escape(source.name), " ", rest, flags=re.IGNORECASE)
    # The ban on age is about people, not cars.
    rest = re.sub(r"\b(older car|car age)\b", " ", rest, flags=re.IGNORECASE)
    if found := BANNED.search(rest):
        yield "banned", f'"{found[0]}"'
    simulated = "in the simulated data" in rest.lower()
    if re.search(r"\bconfirm", rest, re.IGNORECASE) and not simulated:
        yield "confirmed", 'must say "in the simulated data"'


def _new_words(sentence: str, cited: str, source: Evidence):
    """Words that are neither in the evidence nor joining words. Singular and plural are equal."""
    allowed = {word.removesuffix("s") for word in _words(f"{source.text} {GLUE}")}
    # IDs such as S1 and 957_13 are checked as names.
    rest = re.sub(r"\b\w*\d\w*\b", " ", sentence)
    for word in sorted(w for w in _words(rest) if w.removesuffix("s") not in allowed):
        yield "new word", f'"{word}" is not in {cited}'


def _meaning(sentence: str, source: Evidence):
    """Two false meanings that can be made from the evidence's own words."""
    rest = re.sub(re.escape(source.name), " ", sentence, flags=re.IGNORECASE)
    if re.search(r"\b(is|are|was|were|been) confirmed\b", rest, re.IGNORECASE):
        # Only counted or listed claims are confirmed. Never this claim, a garage or a person.
        # Listed claims are swapped for a word first, so that party numbers can be removed.
        plain = PARTY.sub(" ", CLAIM_ID.sub(" listed ", rest))
        if not re.search(r"(\d|\blisted\b)[^.]*\b(is|are) confirmed\b", plain):
            yield "who is confirmed", "must say how many claims, or which ones, are confirmed"
    if source.fixed and source.name and sentence not in source.fixed:
        # An innocent explanation is a possibility. Its words may not become a fact.
        found = _words(source.text.replace(" ".join(source.fixed), " ") + f" {GLUE}")
        only = _words(" ".join(source.fixed)) - found
        if _words(sentence) & only and "possible" not in _words(sentence):
            yield "stated as fact", 'must say "possible"'


def _line(line: str, known: dict[str, Evidence]):
    if odd := re.search(r"[^\x20-\x7e]|[<>*#`|\\{}~^=;]|//", line):
        yield "characters", f"{odd[0]!a} is not allowed"
    ids = re.findall(r"\[([^\[\]]*)\]", line)
    if not ids:
        yield "no ID", "there is no evidence ID"
        return
    ending = re.fullmatch(r"([^\[\]]*\w[^\[\]]*\.) ?\[([^\[\]]*)\]", line)
    if len(ids) > 1 or "," in ids[0]:
        yield "one ID", "there must be exactly one evidence ID"
        return
    if ids[0] not in known:
        yield "unknown ID", f"{ids[0]} is not in this pack"
        return
    if not ending:
        yield "format", "a line must be a sentence, a full stop and then its evidence ID"
        return
    sentence = ending[1]
    if len(sentence) > MOST_CHARACTERS:
        yield "length", f"the sentence is longer than {MOST_CHARACTERS} characters"
    if re.search(r"[.!?](?=\s|[A-Za-z])", sentence[:-1]):
        yield "one sentence", "there is more than one sentence on the line"
    source = known[ids[0]]
    found = [*_facts(sentence, ids[0], source), *_wording(sentence, source)]
    # Last, because a changed fact also uses new words, and its own rule explains it better.
    found = found or [*_new_words(sentence, ids[0], source)]
    yield from found or _meaning(sentence, source)


def check(text: str, pack: dict) -> list[Problem]:
    """Every problem found. The wording may be shown only if the list is empty."""
    known = evidence(pack)
    lines = [line.strip(" ") for line in text.split("\n") if line.strip(" ")]
    found = []
    if not lines:
        found.append(Problem(0, "length", "the summary is empty"))
    if len(lines) > MOST_SENTENCES:
        found.append(Problem(0, "length", f"more than {MOST_SENTENCES} sentences"))
    for number, line in enumerate(lines, start=1):
        found += [Problem(number, rule, detail) for rule, detail in _line(line, known)]
    return found


def omissions(text: str, pack: dict) -> list[Problem]:
    """Flagged signals that a summary leaves out, or mentions without saying they are flagged."""
    lines = [line.strip(" ") for line in text.split("\n") if line.strip(" ")]
    found = []
    for signal in pack["signals"]:
        if signal["status"] != "flagged":
            continue
        about = [n for n, line in enumerate(lines, 1) if line.endswith(f"[{signal['id']}]")]
        if not any(RESULTS["flagged"].search(lines[n - 1]) for n in about):
            detail = f"must say that {signal['name']} is flagged"
            found.append(Problem(about[0] if about else 0, "omission", detail))
    return found


def verdict(rules: set[str]) -> str:
    """One of five words for a sentence, from the rules it broke. The worst one wins."""
    return next((name for name, group in VERDICTS.items() if rules & group), SUPPORTED)


def verify(text: str, pack: dict) -> list[dict]:
    """Every sentence with its evidence ID, its verdict and the reasons, for the audit trail."""
    problems = check(text, pack) + omissions(text, pack)
    lines = [line.strip(" ") for line in text.split("\n") if line.strip(" ")]
    rows = []
    for number, line in enumerate(lines, start=1):
        mine = [p for p in problems if p.line == number]
        cited = re.search(r"\[([^\[\]]*)\]$", line)
        rows.append(
            {
                "sentence": line,
                "evidence_id": cited[1] if cited else None,
                "verdict": verdict({p.rule for p in mine}),
                "critical": any(p.rule in CRITICAL for p in mine),
                "problems": [f"{p.rule}: {p.detail}" for p in mine],
            }
        )
    return rows


def pack_figures(pack: dict) -> dict[str, str]:
    """What every marked figure on a page must say, by the name in its data-fact mark."""
    wanted = {f["id"]: shown(f["value"]) for f in pack["claim"] + pack["ranking"]}
    for r in pack["reasons"]:
        wanted[f"{r['id']}.effect"] = r["effect"].capitalize()
        wanted[f"{r['id']}.value"] = r["value"]
        wanted[f"{r['id']}.typical"] = r["typical_checked_claim"]
    for s in pack["signals"]:
        wanted[f"{s['id']}.status"] = s["status"].capitalize()
        wanted[f"{s['id']}.reason"] = s["reason"]
        wanted[f"{s['id']}.innocent"] = s["innocent_explanation"]
    return wanted


def check_page(html: str, pack: dict) -> list[str]:
    """Every marked figure that differs from the pack, and every evidence ID it does not have."""
    wanted, found = pack_figures(pack), []
    for name, text in re.findall(r'data-fact="([^"]+)"[^>]*>([^<]*)<', html):
        if name not in wanted or unescape(text) != str(wanted[name]):
            found.append(f"{name} is shown as {unescape(text)!r}")
    known = set(evidence(pack))
    for ids in re.findall(r'class="id">\[?([^<\]]+)', html):
        found += [f"{i} is not in the pack" for i in ids.split(", ") if i not in known]
    return found
