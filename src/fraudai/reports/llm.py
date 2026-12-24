"""Asks a model on this computer to word a summary, and shows it only if the checker passes it.

The model is run by Ollama (decision 44). It sees one evidence pack and nothing else.

Run the agreed test, on the top 20 claims of each run (Ollama and Postgres must be running):
    uv run python -m fraudai.reports.llm 21 22
"""

import hashlib
import http.client
import json
import re
import sys
import urllib.request
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

from fraudai.audit.store import read_pack
from fraudai.db import connect_postgres
from fraudai.evidence.pack import LockedPack
from fraudai.reports.check import MOST_SENTENCES, check, omissions, sentences, verify
from fraudai.settings import ROOT
from fraudai.signals import FLAGGED

# These are here, not in config/settings.yaml, because changing the settings code would stop
# earlier runs from being rebuilt. They cannot change a flag.
MODEL = "granite4.2:8b"
ADDRESS = "http://127.0.0.1:11434"  # this computer only
ATTEMPTS = 3
SECONDS = 120  # for one attempt, including loading the model the first time

WRITTEN, UNREACHABLE = "written", "The LLM could not be used"
FAILED, OFF = "The wording did not pass its checks", "The LLM was switched off"
UNSAFE = "A value in the claim data is not safe to give to the LLM"
LOG = ROOT / "output" / "verification" / "log.jsonl"

PROMPT = """You write one sentence about each piece of evidence in a motor insurance claim.
A person decides what happens to the claim. You never judge it.

You are given some items. Write exactly one full sentence for every item.
A strict program checks every sentence, so follow these rules:
- Copy names, numbers and key words exactly as the item writes them. Never round a number.
- Keep numbers in the order the item gives them. Never write a number as a word.
- Use the item's name word for word.
- Use only what the item says. Do not add opinions, advice or causes.
- If you use the word "confirmed", also say "in the simulated data".
- Do not mention fraud, guilt, suspicion, age or gender, unless the item's name has the word.
- Keep each sentence under 25 words, with no full stop except at the end.

Examples from another subject:
Item: Engine size is 2.4, typical checked claim is 1.6, this raised the score
Sentence: The engine size is 2.4, against 1.6 for a typical checked claim, and this raised the score.
Item: Has a tow bar is yes, typical checked claim is 20% of checked claims do, this lowered the score
Sentence: Has a tow bar is yes, while 20% of checked claims do, and this lowered the score.
Item: Night trips. Result: flagged. 3 of 8 trips (38%) were at night. The usual rate is 10%.
Sentence: Night trips is flagged, because 3 of 8 trips (38%) were at night and the usual rate is 10%.
Item: Possible innocent explanation: A night worker drives late.
Sentence: A possible innocent explanation is that a night worker drives late."""
PLAIN = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2011": "-"})


class Summary(NamedTuple):
    status: str
    lines: tuple[str, ...] = ()  # only ever filled with wording that passed every check
    attempts: int = 0
    model: str = ""
    prompt: str = ""
    problems: tuple[list[str], ...] = ()  # for each failed attempt, the rules it broke
    trail: tuple[list[dict], ...] = ()  # every attempt, sentence by sentence, for the log only


NO_SUMMARY = Summary(OFF)


def prompt_version() -> str:
    """Changes by itself whenever the prompt does."""
    return hashlib.sha256(PROMPT.encode()).hexdigest()[:8]


def why_flagged(signal: dict) -> tuple[str, str]:
    """The part of the reason that set off the flag, and the innocent explanation that fits it.

    S2 has two checks. Giving the model both let it blame the wrong one.
    """
    part, found = [], ""
    for sentence in sentences(signal["reason"]):
        if "cut-off" not in sentence:
            part.append(sentence)
            continue
        if "at or" in sentence:  # this check reached its cut-off
            found = " ".join(part)
            break
        part = []
    innocent = sentences(signal["innocent_explanation"])
    # S2's second explanation is the one for having few connections.
    fits = innocent[1] if signal["id"] == "S2" and "The usual number" in found else innocent[0]
    return found or signal["reason"], fits


def plan(pack: dict) -> dict[str, tuple[str, str]]:
    """What the summary must cover: {slot: (evidence ID, text)}. Code decides this, not the LLM.

    Every flagged signal, then what raised the score, then an innocent explanation.
    """
    flagged = [s for s in pack["signals"] if s["status"] == FLAGGED]
    chosen = {
        s["id"]: (s["id"], f"{s['name']}. Result: {s['status']}. {why_flagged(s)[0]}")
        for s in flagged
    }
    room = MOST_SENTENCES - 1 if flagged else MOST_SENTENCES  # one is kept for the explanation
    # With nothing flagged, what lowered the score is shown too, as it is in the same list.
    for r in [r for r in pack["reasons"] if r["push"] > 0 or not flagged][: room - len(flagged)]:
        # One sentence, because the model copies full stops and each line may hold only one.
        text = f"{r['name']} is {r['value']}, typical checked claim is {r['typical_checked_claim']}"
        chosen[r["id"]] = (r["id"], f"{text}, this {r['effect']}")
    if flagged:
        first = flagged[0]
        text = f"Possible innocent explanation: {why_flagged(first)[1]}"
        chosen["innocent"] = (first["id"], text)
    return chosen


def template_lines(pack: dict) -> list[str]:
    """The same summary, worded by code. Shown if the LLM fails, and the baseline it must beat."""
    lines = []
    for slot, (evidence_id, text) in plan(pack).items():
        if slot == "innocent":
            said = text.removeprefix("Possible innocent explanation: ").removesuffix(".")
            sentence = f"A possible innocent explanation is that {said[0].lower()}{said[1:]}"
        elif slot.startswith("S"):
            name, _, reason = text.partition(". Result: flagged. ")
            parts = [p.removesuffix(".") for p in sentences(reason)]
            parts = [p if p[:1].isdigit() else p[0].lower() + p[1:] for p in parts]
            sentence = f"{name} is flagged, because {' and '.join(parts)}"
        else:
            sentence = text
        lines.append(f"{sentence}. [{evidence_id}]")
    return lines


def safe_values(pack: dict) -> bool:
    """False if a value could hold an instruction to the LLM. Every real value is one short word
    or number, so anything longer is refused, whatever it says."""
    values = [str(r["value"]) for r in pack["reasons"]]
    return all(re.fullmatch(r"[\w.,/%-]{1,30}", value) for value in values)


def _request(path: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        ADDRESS + path, data=data, headers={"Content-Type": "application/json"}
    )
    # No proxy, so the evidence cannot be sent through another computer.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=SECONDS) as answer:
        return json.load(answer)


def model_version() -> str:
    """The model's name and the start of its fingerprint, because a name can be updated."""
    for model in _request("/api/tags")["models"]:
        if model["name"] == MODEL:
            return f"{MODEL} ({model['digest'][:12]})"
    raise LookupError(f"{MODEL} has not been downloaded")


def ask(messages: list[dict], slots: list[str], attempt: int) -> str:
    """The model's reply. Ollama is told the shape of it, but that is not trusted."""
    shape = {
        "type": "object",
        "properties": {slot: {"type": "string"} for slot in slots},
        "required": slots,
    }
    # The same words every time at first. Later attempts vary, or they would repeat the mistake.
    temperature = 0 if attempt == 1 else 0.7
    options = {"temperature": temperature, "seed": attempt, "num_ctx": 4096, "num_predict": 600}
    body = {"model": MODEL, "messages": messages, "format": shape, "options": options}
    return _request("/api/chat", body | {"stream": False, "think": False})["message"]["content"]


def to_lines(reply: str, chosen: dict[str, tuple[str, str]]) -> list[str]:
    """One line for each item, ending with its ID. The result is what gets checked."""
    written = json.loads(reply)
    if not isinstance(written, dict) or set(written) != set(chosen):
        raise ValueError("the reply does not cover exactly the chosen items")
    lines = []
    for slot, (evidence_id, _) in chosen.items():
        # One line each, or a line break would move every later sentence to the wrong item.
        sentence = " ".join(str(written[slot]).translate(PLAIN).split())
        lines.append(f"{sentence.removesuffix('.')}. [{evidence_id}]")
    return lines


def summarise(pack: dict) -> Summary:
    """A checked summary, or the reason there is none. It never stops a report being made."""
    if not safe_values(pack):
        return Summary(UNSAFE)
    chosen = plan(pack)
    listed = "\n".join(f"{slot} | {text}" for slot, (_, text) in chosen.items())
    messages = [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": f"The items:\n{listed}"},
    ]
    failed, trail, model, prompt = [], [], MODEL, prompt_version()
    try:
        model = model_version()
        for attempt in range(1, ATTEMPTS + 1):
            reply = ask(messages, list(chosen), attempt)
            try:
                lines = to_lines(reply, chosen)
            except ValueError:
                rules, feedback = ["format"], "Write one sentence for every item, and no others."
                trail.append([])  # no sentence could be read from the reply
            else:
                text = "\n".join(lines)
                problems = check(text, pack) + omissions(text, pack)
                trail.append(verify(text, pack))
                if not problems:
                    done = (attempt, model, prompt, tuple(failed), tuple(trail))
                    return Summary(WRITTEN, tuple(lines), *done)
                rules = [p.rule for p in problems]
                slots = list(chosen)
                feedback = "\n".join(f"{slots[p.line - 1]}: {p.detail}." for p in problems)
            failed.append(rules)
            messages += [
                {"role": "assistant", "content": reply},
                {
                    "role": "user",
                    "content": f"The program blocked this:\n{feedback}\nWrite all of it again. "
                    "Keep each item's name word for word, inside a full sentence like the examples.",
                },
            ]
    except (OSError, http.client.HTTPException, LookupError, ValueError):
        return Summary(UNREACHABLE, (), len(failed), model, prompt, tuple(failed), tuple(trail))
    return Summary(FAILED, (), ATTEMPTS, model, prompt, tuple(failed), tuple(trail))


def log_verification(locked: LockedPack, run_id: int, summary: Summary, path: Path) -> bool:
    """Add one line saying what was checked and the result, including wording that was blocked.
    False if it could not be saved, because a report must still be made."""
    line = {
        "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "run": run_id,
        "pack": locked.pack_id,
        "version": locked.version,
        "fingerprint": locked.fingerprint,
        "status": summary.status,
        "model": summary.model,
        "prompt": summary.prompt,
        "attempts": summary.trail,
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as log:
            log.write(json.dumps(line, ensure_ascii=False) + "\n")
    except OSError:
        return False
    return True


def top_packs(run_id: int, first: int, last: int) -> list[LockedPack]:
    """A run's packs for these places on its list."""
    with connect_postgres() as connection:
        ids = connection.execute("SELECT pack_id FROM run_packs WHERE run_id = %s", (run_id,))
        packs = [read_pack(connection, run_id, row[0]) for row in ids.fetchall()]
    places = {pack.read()["ranking"][0]["value"]: pack for pack in packs}
    return [places[place] for place in range(first, last + 1)]


def main() -> None:
    if len(sys.argv) not in (2, 3, 5):
        raise SystemExit("Give one or two runs, then, if you like, the first and last place")
    runs = [int(run) for run in sys.argv[1:3]]
    first, last = (int(place) for place in sys.argv[3:]) if len(sys.argv) == 5 else (1, 20)
    print(f"{MODEL}, prompt {prompt_version()}. The data is simulated.")
    records, broken = [], Counter()
    for run_id in runs:
        results = []
        for locked in top_packs(run_id, first, last):
            summary = summarise(locked.read())
            if summary.status == UNREACHABLE:
                raise SystemExit("Ollama is not answering, or the model is not downloaded")
            results.append(summary)
            broken.update(rule for rules in summary.problems for rule in set(rules))
            records.append({"pack": locked.pack_id, **summary._asdict()})
        passed = [s for s in results if s.status == WRITTEN]
        at_once = sum(s.attempts == 1 for s in passed)
        print(
            f"Run {run_id}: {len(passed)} of {len(results)} summaries passed, {at_once} first time"
        )
    print("Rules broken, counted once for each blocked attempt:", dict(broken.most_common()))
    output = ROOT / "output" / f"summaries_{first}_to_{last}.json"
    output.write_text(json.dumps(records, indent=1), encoding="utf-8")
    print(f"Every summary is in {output.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
