"""Checks wording from an LLM against the locked evidence, before anyone sees it (decision 43).

It is strict on purpose. A correct sentence may be blocked, and then the report has no summary.
It cannot judge meaning: a false sentence with a real ID and no wrong numbers can still pass.
"""

import re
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
    yield from _facts(sentence, ids[0], known[ids[0]])
    yield from _wording(sentence, known[ids[0]])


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
