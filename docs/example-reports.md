# Example reports

These are the three reports the system made for one claim, **3120_12**, the claim the [guided tour](../README.md#try-it) follows. All data is simulated. The claim was number 3 of 1,465 new claims in run 104, and three of its four signals are flagged. A flag is a reason to look, not a finding: a person decides what happens next.

| Report | For | Picture | Page |
| --- | --- | --- | --- |
| Investigator | Someone looking into the claim | [picture](examples/3120_12_investigator.png) | [HTML](examples/3120_12_investigator.html) |
| Claims handler | Someone deciding the next step, on one printed page | [picture](examples/3120_12_handler.png) | [HTML](examples/3120_12_handler.html) |
| Auditor | Someone checking the flag was made fairly and can be repeated | [picture](examples/3120_12_auditor.png) | [HTML](examples/3120_12_auditor.html) |

GitHub shows the HTML files as code. Download one to open it in a browser, or use the pictures.

## How a report is built

1. **Rank and gather.** Code ranks the new claims, works out the four signals and gathers every fact about a listed claim into an *evidence pack*. Each fact has an ID: `C` for claim facts, `K` for its place on the list, `R` for what moved the score, `S1` to `S4` for the signals, and `N` for notes.
2. **Lock.** The pack is saved in Postgres with a *fingerprint*, a short code worked out from its exact text (`src/fraudai/evidence/pack.py`, `src/fraudai/audit/store.py`). If one character changes, the fingerprint no longer matches and the pack is refused.
3. **Summarise, optionally.** A small language model on the owner's computer writes a few sentences from the pack (`src/fraudai/reports/llm.py`). The checker (`src/fraudai/reports/check.py`) rejects any sentence without an evidence ID, with an unknown ID, with a number or a word that its evidence does not have, or with banned words such as "fraudulent". If the model fails, code words the summary instead and says so (decision 60). If it is switched off, the report says "Summary unavailable" and is otherwise complete.
4. **Fill a page.** `report()` in `src/fraudai/reports/render.py` reads the locked pack and fills a template in `templates/`. The template escapes every value, so text from the data can never act as code. Fixed wording comes from the templates. Every figure comes from the pack, or from the run record in the auditor report.

These examples were made with:

```
uv run python -m fraudai.reports.render 104 46_network/3120_12
```

The pictures were saved with Chrome's headless mode, for example:

```
chrome --headless=new --hide-scrollbars --window-size=1000,2490 --screenshot=3120_12_handler.png 3120_12_handler.html
```

## Parts every report shares

| Section | What it shows | Where it comes from |
| --- | --- | --- |
| Heading | The claim, the report type, and its place on the list | Claim `C1` and ranking `K1`, `K3`, `K4` (`templates/base.html`) |
| Signal strip | The four results at a glance. Flagged is solid orange, nothing found is plain grey, could not check is dashed purple, always with the words | Each signal's status in the pack |
| Notes | The data is simulated, a person decides, and the reasons are not suspicious in themselves | Notes `N1` to `N3` in the pack |
| Summary | A few sentences from the language model, each ending with the evidence it uses, and a line saying who wrote it | `summarise()` in `llm.py`, passed by `check.py` |
| Evidence IDs | The small grey codes such as `[S1]` after a fact | The pack. They let a reader check any sentence against its evidence |

## Investigator report

[Picture](examples/3120_12_investigator.png). For someone looking into the claim, with everything needed to start.

| Section | What it shows | Where it comes from |
| --- | --- | --- |
| Why this claim was picked | The details that moved the score most, against a typical checked claim. Here: 64.7% of its connected, checked claims are confirmed, against 4.2% | Reasons `R1` to `R4` (`parts.reasons`) |
| The four signals | Each signal's result, its reason and a possible innocent explanation, such as "a busy garage is linked to many claims" | Signals `S1` to `S4` (`src/fraudai/signals/`, `parts.signal`) |
| How the findings fit together | What to know before adding the flags up. Here: all 11 confirmed claims come through Garage 144, so they are one connection, and the claim has too few connections for a busy garage to explain it | `together()` in `src/fraudai/reports/findings.py` |
| What points the other way | Signals that found nothing, and details that lowered the score. Here: the claim is not high for the car, and the car is newer than usual | `pointing_away()` in `findings.py` |
| Connections | The claims behind the signals, grouped when they say the same thing. Here: 11 confirmed claims through Garage 144, and one earlier claim on the same policy | `connections()` in `render.py` |
| What we could not check | Signals that lacked data. Here, none | The pack's gaps (`parts.gap_list`) |
| Suggested first checks | Fixed sentences chosen by the flagged signals, such as "Find out how Garage 144 came to be on this claim" | `suggested_checks()` in `render.py` |
| How far to trust this | The score only puts claims in order, and most listed claims were not confirmed cases in tests | Fixed wording (`parts.limits`) |
| Claim facts and source | Every claim fact, the dataset, and the pack's fingerprint | Facts `C1` to `C9` and `K1` to `K4` |

## Claims handler report

[Picture](examples/3120_12_handler.png). For someone deciding the next step. It prints on one page.

| Section | What it shows | Where it comes from |
| --- | --- | --- |
| What to do next | One action from a fixed rule. Here: pass the claim to an investigator, because signals are flagged | `next_actions()` in `render.py`, agreed in decision 42 |
| Main claim facts | Amount, car value, type of cover, garage and broker | Five facts picked by `MAIN_FACTS` in `render.py` |
| What raised the score | Only the details that raised it | Reasons with a positive effect |
| The four signals | One row per signal: result, reason and innocent explanation | Signals `S1` to `S4` |
| What we could not check | As in the investigator report | The pack's gaps |
| How far to trust this | One line saying what the score does and does not mean | Fixed wording in `templates/handler.html` |

## Auditor report

[Picture](examples/3120_12_auditor.png). For someone checking that the flag was made fairly and can be repeated.

| Section | What it shows | Where it comes from |
| --- | --- | --- |
| The run behind this flag | Run 104, when it was saved, the Git commit, and fingerprints of the pack, the data and the answers | The `runs` table (`read_run()` in `render.py`) |
| Can this flag be repeated? | Whether the pack still matches its fingerprint, and the command that rebuilds the flag from the saved code | The lock check, and `audit/store.py` |
| How the summary was made | The model, the prompt version, and for each attempt how many sentences were supported and which rules were broken | The summary's record |
| Human decision | Every decision about the claim, oldest first. Here: D4, "request more information", made as practice when the review step was built | The `decisions` table, which refuses any change or deletion |
| Was it fair? | Age and gender are not used, and every signal has an innocent explanation | Fixed wording. The loader drops age and gender, which `tests/unit/test_load.py` checks |
| Why this claim was picked | As in the investigator report, plus the size of each effect | Reasons with their effect sizes |
| The four signals | Every number each signal used | The signals' evidence |
| How the findings fit, what points the other way, connections, could not check, how far to trust this, claim facts | As in the investigator report | The pack, `findings.py` and fixed wording |
| Settings the run used | Every setting, such as the review share of 10% | The run record |
| The exact locked text | The pack itself, character for character, as fingerprinted | The `packs` table |

## What these examples do not show

- **A "could not check" result.** None of the 294 saved packs has one, so it appears only in the tests.
- **A claim with no signal flagged.** Most listed claims have none: 92 of 147 in the network dataset's review list, and 132 of 147 in the no-network one. Their reports say so and rely on the reasons. The [demo](../README.md#try-it) makes reports for two of them.
- **A real decision.** D4 was entered while building the review step and is labelled as practice. The tour shows all four outcomes as a labelled replay.
