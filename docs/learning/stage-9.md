# Stage 9: a guided tour for recruiters

## What we built

A guided tour that shows the whole system in about five minutes, with nothing to install beyond the project itself. `uv run python -m fraudai.reports.demo` now builds nine plain web pages in `output/tour/` and opens them in the browser. The folder works on its own, so it can be zipped and sent. All data is simulated.

## How it works

1. **Sample files** (task 9.1). Two small files in `data/sample/`, made by code: run 104's record (settings, commit and fingerprints, no data rows), and totals per dataset plus the final test's averages. `ranking/summary.py` counts the totals, because only ranking code may open the fraud answers. A test checks that neither file holds a claim ID or an answer column.
2. **Steps 1 to 5** (task 9.2). Start, making the data, loading it, ranking, and locking the evidence. Two steps run live when the tour is built: the real loader refuses a made-up file with a `Fraud` column, and the real lock refuses a pack with 1 added to the claim amount. Each live box says when it ran. A drawing of claim 3120_12's links is made from its locked pack, so no database is needed.
3. **Steps 6 to 9** (task 9.3). The case, a redrawn review form, the four outcomes, and what the project showed. The reports are made by the usual report code. The review is a replay: its decisions show reviewer `DEMO` and the note "Demo replay, not saved", and are never written anywhere.
4. **Opening it** (task 9.4). The demo builds the tour and opens it with Python's `webbrowser`, except on GitHub's computer, which checks only that it was built.

## Words to know

| Word | Meaning here |
| --- | --- |
| Replay | Showing what the system does with made-up input, without saving anything, such as the DEMO decisions |
| Live step | A step that really runs the system's code when the tour is built, such as the loader refusing the `Fraud` column |
| Relative link | A link to a file in the same folder, such as `outcomes.html`, so the pages still work after zipping |
| Static site | Plain pages with no server or JavaScript behind them, like our tour |

## Choices we made

| Choice | Why | Cost |
| --- | --- | --- |
| Replay the review, not the live n8n form | The demo always works, and cannot add permanent decisions, which the database refuses to delete | It is a picture of the form, not the real flow |
| Label every replayed row in the row itself | A screenshot of any single page still shows it is a replay | The auditor template gained one line for a row label |
| Count the totals in `ranking/` | The labels guard allows only ranking code to open the answers, and we kept the guard unchanged | Decision 54 needed a one-line amendment |
| Take the `Fraud` column name from `ranking/split.py` | Same guard: the tour names the column only to show it being refused | One new constant in ranking code |
| Build live steps when the tour is built | A zipped copy can still show real results, with the date they were made | A zipped copy shows the last build, not a new run |

## Limits

- Nobody other than the owner has tried the tour, so whether a recruiter gets through it in five minutes is open.
- The review is a replay, not the live n8n flow.
- The tour shows reports without a summary, because the language model runs only on the owner's computer.
- The repository is private, so a recruiter can see the tour only if the owner sends the folder or the repository is opened to them.

## Likely interview questions

**Why is the review a replay and not the real form?**
The real form needs the databases and n8n running, which a recruiter will not set up. Decisions are permanent, so a live demo would leave fake decisions in the record forever. The replay shows the real reports with made-up rows, each labelled "Demo replay, not saved".

**How did you stop the demo's fake records from looking real?**
Every replayed row shows reviewer DEMO and the note "Demo replay, not saved", in the row itself. Replay rows are numbered "Replay 1" rather than with a database number, and a test checks every one.

**Why does the tour add no fraud logic?**
It only shows what the system already made: saved results, locked packs and the usual report code. Its code lives with the reports, apart from the totals, which sit with the ranking code because that is the only code allowed to open the answers.
