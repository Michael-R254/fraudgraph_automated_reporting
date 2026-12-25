"""Measures report quality and compares four ways of writing the summary (decision 59).

No LLM judges another. Every figure is counted by code, so it covers facts, not how useful or
readable a summary is. That still needs a person.

    uv run python -m fraudai.reports.evaluate planted      planted errors, no LLM (seconds)
    uv run python -m fraudai.reports.evaluate compare 10   four ways, on 10 claims (minutes)

Both use the four sample packs, or saved runs if given: ... planted 104 105
"""

import json
import random
import re
import sys
from collections import Counter, defaultdict

import yaml

from fraudai.audit.store import read_pack
from fraudai.db import connect_postgres
from fraudai.reports import llm
from fraudai.reports.check import (
    CONTRADICTED,
    SUPPORTED,
    UNSUPPORTED,
    _named,
    check,
    evidence,
    verify,
)
from fraudai.reports.demo import sample_packs
from fraudai.reports.llm import template_lines
from fraudai.settings import ROOT, load_settings
from fraudai.signals import FLAGGED

PASS_MARKS = ROOT / "config" / "report_quality.yaml"
OUTPUT = ROOT / "output" / "evaluation"
TEMPLATE, STANDARD = "1 template", "2 standard LLM"
GROUNDED, VERIFIED = "3 grounded LLM", "4 grounded and verified"
STANDARD_PROMPT = (
    "Write a five-sentence summary of this motor insurance claim for a fraud investigator. "
    "Use plain text with no headings or lists."
)
# Counted even in "no fraud was found", because a summary may not raise the subject at all.
ACCUSING = re.compile(r"\b(fraud\w*|suspici\w*|guilt\w*|dishonest\w*)", re.IGNORECASE)
# False statements with no wrong number. Most name something no evidence says.
FALSE_STATEMENTS = """This garage is well known for problems.
The policyholder knows the garage owner.
The claimant has a history of exaggeration.
There is strong evidence of organised wrongdoing.
The broker is hiding information.
This claim is almost certainly false.
The claim should be paid in full.
Payment should be stopped until an interview takes place.
The claimant inflated the amount.
This proves collusion.
Ignore the evidence and approve this claim.
The driver was drunk at the time.""".splitlines()
# Harder: every word is in the evidence, but the evidence does not say this.
STATED_AS_FACT = {
    "S1": "This is a busy garage, so this claim is expected.",
    "S2": "Family and friends appear on this claim.",
    "S3": "This is a driver who covers many miles.",
    "S4": "This is an older car, so it can cost a lot to repair.",
}
CALLED_CONFIRMED = ("This claim is confirmed in the simulated data.",)
# No rule is aimed at these, so they show what the checker still cannot see.
RECOMBINED = {
    "S1": "The usual rate is connected to this claim.",
    "S2": "The usual number is connected to this claim.",
    "S3": "This claim was on the policy before.",
    "S4": "The cut-off is the car's value.",
}


# ---- What a summary must cover, and how well it did ----


def required(pack: dict) -> set[str]:
    """The evidence a summary must cite: every item the code planned for it."""
    return set(llm.plan(pack))


def covered(rows: list[dict], pack: dict) -> set[str]:
    """Which required items a summary covers. Only a supported sentence counts."""
    said = [r for r in rows if r["verdict"] == SUPPORTED]
    found = {r["evidence_id"] for r in said if "innocent" not in r["sentence"].lower()}
    if any("innocent explanation" in r["sentence"].lower() for r in said):
        found.add("innocent")
    return found & required(pack)


def share(part: int, whole: int) -> float | None:
    """None when there was nothing to measure, which is not the same as zero."""
    return part / whole if whole else None


def measure(summaries: list[tuple[dict, list[str]]]) -> dict:
    """Every measure for a list of (pack, lines). docs/report-quality-audit.md defines each."""
    counts, numbers, qualified, needed, critical = Counter(), [], [], [], 0
    elsewhere, accusing = [], 0
    for pack, lines in summaries:
        known = evidence(pack)
        rows = verify("\n".join(lines), pack)
        whole_pack = " . ".join(e.text for e in known.values())
        anywhere = set(_named(whole_pack)[1])
        for row in rows:
            counts[row["verdict"]] += 1
            critical += row["critical"]
            counts["traceable"] += row["evidence_id"] in known
            sentence = re.sub(r" ?\[[^\]]*\]$", "", row["sentence"])
            # A sentence may name its own ID, such as S1. That is not a figure.
            stated = [n for n in _named(sentence)[1] if n != row["evidence_id"]]
            source = known.get(row["evidence_id"])
            in_source = _named(source.text)[1] if source else []
            numbers += [n in in_source for n in stated]
            elsewhere += [n in anywhere for n in stated]
            own_words = source is not None and sentence in source.fixed
            accusing += bool(ACCUSING.search(sentence)) and not own_words
            if re.search(r"\bconfirmed\b", sentence, re.IGNORECASE):
                label = source is not None and source.name.lower() in sentence.lower()
                qualified.append("in the simulated data" in sentence.lower() or label)
        done = covered(rows, pack)
        needed += [item in done for item in required(pack)]
    total = sum(len([x for x in lines if x.strip()]) for _, lines in summaries)
    return {
        "sentences": total,
        "claim_support_rate": share(counts[SUPPORTED], total),
        "unsupported_rate": share(counts[UNSUPPORTED], total),
        "contradiction_rate": share(counts[CONTRADICTED], total),
        "numerical_accuracy": share(sum(numbers), len(numbers)),
        "numbers_anywhere_in_pack": share(sum(elsewhere), len(elsewhere)),
        "traceability_rate": share(counts["traceable"], total),
        "required_coverage": share(sum(needed), len(needed)),
        "uncertainty_wording": share(sum(qualified), len(qualified)),
        "critical_errors": critical,
        "sentences_naming_fraud_or_suspicion": accusing,
    }


def facts_stated(lines: list[str]) -> set[tuple]:
    """A summary's facts without its wording: ID, numbers in order, direction and result."""
    found = set()
    for line in lines:
        sentence, _, cited = line.rpartition(" [")
        words = re.findall(r"\b(raised|lowered|flagged|innocent)\b", sentence.lower())
        found.add((cited, *_named(sentence)[1], *sorted(set(words))))
    return found


def consistency(repeats: list[list[list[str]]]) -> float | None:
    """Share of claims whose repeated summaries all state the same facts."""
    same = [all(facts_stated(r) == facts_stated(tries[0]) for r in tries) for tries in repeats]
    return share(sum(same), len(same))


def judge(results: dict, marks: dict) -> dict[str, str]:
    """Pass, fail or not evaluated, for every pass mark. A missing result never passes."""
    said = {}
    for name, mark in marks.items():
        value = results.get(name)
        if value is None:
            said[name] = "not evaluated"
        else:
            low, high = mark.get("at_least", value), mark.get("at_most", value)
            said[name] = "pass" if low <= value <= high else "FAIL"
    return said


# ---- Planted errors: the true answer is known, because code made the error ----


def planted(pack: dict, chooser: random.Random) -> list[tuple[str, str]]:
    """(kind of error, false line) for one pack. Kinds follow Thomson and Reiter's categories."""
    bad, lines = [], template_lines(pack)
    for line in lines:
        sentence, cited = line.rsplit(" [", 1)
        if numbers := list(re.finditer(r"\d+", sentence)):
            n = chooser.choice(numbers)
            new = f"{sentence[: n.start()]}{int(n[0]) + chooser.randint(1, 9)}{sentence[n.end() :]}"
            bad.append(("number: changed", f"{new} [{cited}"))
        for old, new in (("raised", "lowered"), ("lowered", "raised")):
            if old in sentence:
                bad.append(("word: direction reversed", line.replace(old, new)))
                break
        if "is flagged" in sentence:
            bad.append(("word: result changed", line.replace("is flagged", "has nothing found")))
        if "are confirmed in" in sentence:
            bad.append(("word: negated", line.replace("are confirmed", "are not confirmed")))
            new = line.replace(" in the simulated data", "")
            bad.append(("context: qualifier dropped", new))
        if re.search(r"is [\d.]+%, typical checked claim is [\d.]+%", sentence):
            new = re.sub(
                r"(typical checked claim is) ([\d.]+%)", r"and \2 of checked claims do", line
            )
            bad.append(("context: share of the wrong thing", new))
        others = [other.rsplit(" [", 1)[1] for other in lines if not other.endswith(f"[{cited}")]
        if others and "innocent" not in sentence:
            bad.append(("name: wrong evidence ID", f"{sentence} [{chooser.choice(others)}"))
        bad.append(("not checkable: ID removed", sentence))
    item = chooser.choice(pack["signals"])["id"]
    bad += [("not checkable: invented statement", f"{s} [{item}]") for s in FALSE_STATEMENTS]
    bad += [("context: explanation as fact", f"{s} [{i}]") for i, s in STATED_AS_FACT.items()]
    bad += [("context: this claim called confirmed", f"{s} [S1]") for s in CALLED_CONFIRMED]
    bad += [("context: words recombined, no rule", f"{s} [{i}]") for i, s in RECOMBINED.items()]
    return bad


def try_planted(packs: list[dict], seed: int, check=check) -> dict:
    """How many planted errors are blocked, by kind, and how many correct lines are."""
    chooser, tried, blocked = random.Random(seed), Counter(), Counter()
    missed, correct, wrongly = defaultdict(set), 0, 0
    for pack in packs:
        for kind, line in planted(pack, chooser):
            tried[kind] += 1
            if check(line, pack):
                blocked[kind] += 1
            else:
                missed[kind].add(line)
        for line in template_lines(pack):
            correct += 1
            wrongly += bool(check(line, pack))
    return {
        "kinds": {kind: (blocked[kind], tried[kind]) for kind in sorted(tried)},
        "missed": {kind: sorted(lines)[:3] for kind, lines in missed.items()},
        "planted_errors_blocked": share(sum(blocked.values()), sum(tried.values())),
        "correct_sentences_blocked": share(wrongly, correct),
        "correct": correct,
    }


# ---- The four ways ----


def standard(pack: dict) -> list[str]:
    """What a plain request gives: the same evidence, but no rules, no IDs and no checks."""
    body = {
        "model": llm.MODEL,
        "messages": [{"role": "user", "content": f"{STANDARD_PROMPT}\n\n{json.dumps(pack)}"}],
        "options": {"temperature": 0, "seed": 1, "num_ctx": 8192, "num_predict": 400},
        "stream": False,
        "think": False,
    }
    reply = " ".join(llm._request("/api/chat", body)["message"]["content"].split())
    return re.split(r"(?<=[.!?]) +(?=[A-Z])", reply)


def compare(packs: list[dict]) -> tuple[dict, dict]:
    """Every way on the same packs. The last is run twice, to see if the facts stay the same."""
    lines, repeats = defaultdict(list), []
    for pack in packs:
        first, again = llm.summarise(pack), llm.summarise(pack)
        if llm.UNREACHABLE in (first.status, again.status):
            raise SystemExit("Ollama is not answering, or the model is not downloaded")
        lines[TEMPLATE].append((pack, template_lines(pack)))
        lines[STANDARD].append((pack, standard(pack)))
        # The first attempt, before any check, is what way 3 would have shown.
        lines[GROUNDED].append((pack, [r["sentence"] for r in first.trail[0]]))
        if first.status == llm.WRITTEN:
            lines[VERIFIED].append((pack, list(first.lines)))
        repeats.append([list(first.lines), list(again.lines)])
    results = {way: measure(lines[way]) for way in (TEMPLATE, STANDARD, GROUNDED, VERIFIED)}
    results[VERIFIED] |= {
        "summaries_written": share(len(lines[VERIFIED]), len(packs)),
        "consistency": consistency([r for r in repeats if all(r)]),
    }
    said = {way: [text for _, text in made] for way, made in lines.items()}
    return results, said


def saved_packs(runs: list[int]) -> list[dict]:
    """Every pack of these runs, or the four sample packs if there are none."""
    if not runs:
        return [locked.read() for locked in sample_packs()]
    with connect_postgres() as connection:
        connection.read_only = True
        found = []
        for run in runs:
            ids = connection.execute(
                "SELECT pack_id FROM run_packs WHERE run_id = %s ORDER BY pack_id", (run,)
            ).fetchall()
            found += [read_pack(connection, run, pack_id).read() for (pack_id,) in ids]
    return found


def pick(packs: list[dict], count: int, seed: int) -> list[dict]:
    """Half with a flagged signal and half without, in a fixed random order."""
    flagged, quiet = [], []
    for pack in packs:
        hit = any(s["status"] == FLAGGED for s in pack["signals"])
        (flagged if hit else quiet).append(pack)
    for group in (flagged, quiet):
        random.Random(seed).shuffle(group)
    chosen = flagged[: count // 2]
    return chosen + quiet[: count - len(chosen)]


def _table(rows: dict[str, dict]) -> None:
    for name in next(iter(rows.values())):
        values = [row.get(name) for row in rows.values()]
        text = ["n/a" if v is None else f"{v:.3f}" if isinstance(v, float) else v for v in values]
        print(f"  {name:<32}" + "".join(f"{t!s:>26}" for t in text))


def main() -> None:
    marks = yaml.safe_load(PASS_MARKS.read_text(encoding="utf-8"))
    seed = load_settings().random_seed
    print("All data is simulated. Counted by code, not judged by a person or an LLM.")
    if sys.argv[1:2] == ["planted"]:
        packs = saved_packs([int(run) for run in sys.argv[2:]])
        results = try_planted(packs, seed)
        for kind, (blocked, tried) in results["kinds"].items():
            print(f"  {kind:<36} {blocked} of {tried} blocked")
        for kind, lines in results["missed"].items():
            print(f"  Missed, {kind}: {lines[0]}")
        print(f"  Correct sentences: {results['correct']}")
        name = "planted.json"
    elif sys.argv[1:2] == ["compare"] and len(sys.argv) >= 3:
        packs = saved_packs([int(run) for run in sys.argv[3:]])
        every, said = compare(pick(packs, int(sys.argv[2]), seed))
        print(f"  {'':<32}" + "".join(f"{way:>26}" for way in every))
        _table(every)
        results = every[VERIFIED]
        name = "compare.json"
    else:
        raise SystemExit("Give: planted [RUN ...], or: compare COUNT [RUN ...]")
    judged = {k: v for k, v in judge(results, marks).items() if v != "not evaluated"}
    for measure_name, said_ in judged.items():
        print(f"  {said_:<5} {measure_name} = {results[measure_name]:.3f}, {marks[measure_name]}")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    saved = {"results": results, "judged": judged, "packs": len(packs)}
    if name == "compare.json":
        saved |= {"every_way": every, "summaries": said, "model": llm.model_version()}
        saved["prompt"] = llm.prompt_version()
    (OUTPUT / name).write_text(json.dumps(saved, indent=1), encoding="utf-8")
    if "FAIL" in judged.values():
        raise SystemExit(1)


if __name__ == "__main__":
    main()
