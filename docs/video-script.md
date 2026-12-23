# Explainer video: script and storyboard

For insurance reviewers and recruiters. Length: about 90 seconds, in nine scenes, with a neutral narrator. It answers two questions: why does ranking claims for review help an insurer, and how does this system do it?

Scene 1 is a short AI-generated clip, labelled as an illustration. Every other scene is a recording of the project's own pages.

**On screen throughout scenes 2 to 9:** a small caption, "All data is simulated. A person decides."

## Storyboard

| # | Time | On screen | Words spoken | File to show |
| --- | --- | --- | --- | --- |
| 1 | 0:00–0:06 | Mood clip: a tall stack of plain paper folders on a desk. **Caption for the whole clip: "Illustration, not the system"** | When people can't look closely at every insurance claim, the order they look in matters. | AI-generated clip (brief below) |
| 2 | 0:06–0:16 | The tour's start page. Rest on the opening paragraph, then "It flags, a person decides" | FraudAI puts motor claims in order, so those most worth a closer look reach a person first. All the data here is simulated. | `output/tour/index.html` |
| 3 | 0:16–0:28 | Zoom slowly into the drawing of claim 3120_12, Garage 144 and the orange circles | It links claims through shared garages, brokers and people. This claim's garage has eleven others confirmed in the simulated data. That's a reason to look, not a finding. | `output/tour/loading.html`, "Claim 3120_12 in the graph" |
| 4 | 0:28–0:37 | "Where claim 3120_12 landed" | A model ranks it third of one thousand, four hundred and sixty-five new claims. The top ten percent go to a person. | `output/tour/ranking.html` |
| 5 | 0:37–0:42 | "A changed pack is refused", with its refusal message | The evidence is locked. Change one number, and it's refused. | `output/tour/locking.html` |
| 6 | 0:42–0:49 | The four signal boxes at the top, then scroll to "The four signals" and rest on "Possible innocent explanation" | Each report shows the evidence behind its figures, and gives every signal a possible innocent explanation. | `docs/examples/3120_12_investigator.html` |
| 7 | 0:49–1:00 | The form. Move the pointer over the three choices. Keep the word "Replay" in shot | Then a person decides: pass it to an investigator, dismiss the flag, or ask for more information. The system never turns a claim down. | `output/tour/review.html` |
| 8 | 1:00–1:19 | The "What it found" table. Highlight +0.1536, then +0.0694, then the "No effect" row | Do connections help? Where the pattern was planted, yes. The ranking measure rose by nought point one five four in development, but only nought point nought six nine in the sealed final test. Where nothing was planted, there was no gain. | `output/tour/results.html`, "What it found" |
| 9 | 1:19–1:30 | "What it does not show". End on the project name | So it finds a planted pattern. It hasn't been shown to catch real fraud. An insurer would need to test it on its own data. | `output/tour/results.html`, "What it does not show" |

**Extra caption in scene 8:** "PR-AUC: how well fraud is placed near the top of the list. Most of the gain came from links to already confirmed cases."

## Brief for the mood clip

> A slow camera move across a tall stack of plain paper folders on an office desk, in soft daylight. No people, no readable text, no logos, no screens, no cars. About 6 seconds, 16:9, no sound.

- Leave out people and crashes, so the clip cannot suggest that anyone did something wrong.
- Leave out screens, so it cannot be mistaken for the system.
- If there is no suitable clip, use a plain title card with the same words. Nothing else changes.

## Recording notes

- Run `uv run python -m fraudai.reports.demo` first. It builds the tour in `output/tour/`, which Git does not track.
- Record at 1920 × 1080 with the browser zoomed in, so the text is readable on a phone. Hide bookmarks, other tabs and notifications.
- Use the investigator report from `docs/examples/`, not the tour's copy, which has no summary. Do not film the example auditor report: it shows the owner's initials.
- Add subtitles. Many people watch without sound.
- Show the GitHub address at the end only if the repository is public by then.

## Where each fact comes from

| Scene | Fact | Source |
| --- | --- | --- |
| 1 | No figure is claimed. "When people can't" is a condition, because the project has no data on insurers' workloads | None needed |
| 2 | Puts claims in order; all data is simulated | `README.md`, opening |
| 3 | 11 claims at Garage 144 confirmed in the simulated data | `docs/example-reports.md`, "Investigator report" |
| 4 | Number 3 of 1,465 new claims; the top 10% (147) go to a person | `docs/example-reports.md`; `output/tour/ranking.html` |
| 5 | A pack with one number changed is refused | `README.md`, "Try it" |
| 6 | Evidence IDs and innocent explanations | `docs/example-reports.md`, "Parts every report shares" and "Investigator report" |
| 7 | Three choices; never turns a claim down | `README.md`, "How an insurer could use it" |
| 8 | PR-AUC gain +0.154 on development, +0.069 on the final pair; no-network -0.001 and -0.0006; most of the gain from confirmed cases | `docs/results.md`, RQ1 |
| 9 | Not shown to catch real fraud; an insurer needs a fresh test on its own data | `docs/results.md`, opening; `README.md`, "How an insurer could use it" |
