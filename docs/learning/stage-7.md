# Stage 7: passing a case to a person

## What we built

A way for a person to review a flagged claim and record a decision. n8n shows a form. A small API serves the reports and saves the decision in Postgres. The auditor report then shows it. All data is simulated.

## How it works

1. **API** (`api/main.py`). Two addresses. One sends a saved report and needs no key. The other saves a decision and needs `REVIEW_API_KEY`. It listens only to this computer.
2. **n8n** runs in Docker, on its own network. It reaches the API through `host.docker.internal`, Docker's name for this computer. It cannot find the databases by name.
3. **The form** (`n8n/workflows/review.json`). The reviewer gives initials, a run and a claim. n8n checks that the API has the report, then links to it. The reviewer chooses confirm, dismiss or request more information, and writes a note.
4. **Saving** (`record` in `audit/decisions.py`). The claim must be one the run listed. A decision that repeats the newest one exactly is not saved again. A lock makes requests for one claim wait in turn.
5. **The record.** Decisions sit in their own table, which refuses edits and deletions. Changing one's mind adds a row. Packs are never touched.

## Words to know

| Word | Meaning here |
| --- | --- |
| API | A way for one program to ask another for something, such as n8n asking for the handler report |
| Workflow | n8n's steps, drawn as boxes joined by lines |
| Credential | A secret n8n stores encrypted, such as our review key |
| Idempotent | Doing it twice has the same effect as once. Sending a decision twice stores it once |
| Lock | Makes a second request wait until the first has finished, like one checkout till |

## Choices we made

| Choice | Why | Cost |
| --- | --- | --- |
| n8n only passes things on | Every judgement stays in tested Python code. A test checks the workflow has no code steps | n8n cannot do anything clever |
| Decisions in their own table | A locked pack must never change | Two places to read, joined by run and claim |
| A key only for saving | Reading changes nothing, and links open in a browser | Any program on this computer can read the simulated reports |
| Links to reports, not reports inside the form | n8n's forms clean up HTML, which could change the report | The reviewer opens a second tab |
| Repeat means "same as the newest" | Catches a double click, but still allows going back to an earlier choice | Two reviewers typing the same note twice in a row count as one |

## What went wrong, and what we learned

- My first result page looked for the API's answer in the wrong field. It said "the API did not answer" when a decision had been saved. It now shows n8n's real error.
- n8n's test command clashed with the running n8n, so checks were done through the form instead.

## Limits

- Initials are typed in, not taken from a login. The form has no login of its own, which is acceptable only while n8n is private.
- There is no queue of claims waiting for a decision. The reviewer types the claim ID.
- Decisions are permanent, including practice ones: D1 on run 21, and the three "Practice" notes on run 104.
- Runs 104 and 105 can be rebuilt until the ranking code or `uv.lock` changes. Task 8.2 will add ranking code.

## Likely interview questions

**Why does n8n hold no fraud logic?**
Logic in n8n is hard to test, version and review. Our Python code is tested and its runs can be rebuilt. n8n only carries the case to a person and the decision back.

**How do you stop a decision being saved twice?**
The API compares it with the newest decision for that claim. A lock makes identical requests wait their turn, so only the first is saved. A test sends 8 at once and finds one row.

**Why keep decisions out of the evidence pack?**
The pack is locked, with a fingerprint, so anyone can check that the evidence has not changed. A decision comes later and can change. Keeping them apart lets an auditor see both what the system showed and what the person decided.
